"""The Studio: one object that renders lines, scripts, documents and Reels mixes."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from . import audio, reels
from .config import Settings, get_settings
from .effects import apply_effects, atempo_chain, build_filters, pitch_filters
from .engines import EngineError, engine_chain
from .library import VoiceLibrary
from .models import VoiceSpec
from .presets import resolve_voice
from .script import Segment, markdown_to_segments, parse_script


def read_text_or_path(value: str) -> tuple[str, Path | None]:
    """Accept either a file path or raw text. Returns (text, path_if_file)."""
    if "\n" not in value and len(value) < 1024:
        p = Path(value).expanduser()
        try:
            if p.is_file():
                return p.read_text(encoding="utf-8"), p
        except OSError:
            pass
    return value, None


def _slug(text: str, n: int = 32) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:n].rstrip("-") or "voice")


class Studio:
    def __init__(self, settings: Settings | None = None, engine: str | None = None, fallback: bool = True):
        self.settings = settings or get_settings()
        self.engine = engine or self.settings.default_engine
        self.fallback = fallback
        self.library = VoiceLibrary(self.settings.library_path)

    # ── helpers ───────────────────────────────────────────────────────────
    def resolve(self, voice: str | VoiceSpec | dict | None = None, overrides: dict | None = None) -> VoiceSpec:
        return resolve_voice(voice, overrides, library=self.library.data, default=self.settings.default_voice)

    def output_path(self, name: str | None, hint: str, ext: str = "mp3") -> Path:
        if name:
            p = Path(name).expanduser()
            if not p.suffix:
                p = p.with_suffix(f".{ext}")
            if not p.is_absolute() and p.parent == Path("."):
                p = self.settings.output_dir / p
            return p
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return self.settings.output_dir / f"{stamp}_{_slug(hint)}.{ext}"

    # ── single line ───────────────────────────────────────────────────────
    def render_line(self, text: str, voice: str | VoiceSpec | dict | None = None, *, engine: str | None = None,
                    effects: Any = None, overrides: dict | None = None) -> tuple[Path, dict]:
        """Synthesize one line to an internal WAV with the voice's pitch/speed/volume/effects applied."""
        spec = self.resolve(voice, overrides)
        if effects:
            from .effects import normalize_chain
            spec.effects = [*spec.effects, *normalize_chain(effects)]
        build_filters(spec.effects)  # validate before spending API credits
        errors: list[str] = []
        for eng in engine_chain(engine or self.engine, self.settings, self.fallback):
            raw = audio.tmp_wav("rvs_tts_")
            try:
                res = eng.synthesize(text, spec, raw)
            except EngineError as e:
                errors.append(f"{eng.name}: {e}")
                continue
            except Exception as e:  # network errors etc. -> try next engine
                errors.append(f"{eng.name}: {type(e).__name__}: {e}")
                continue
            filters: list[str] = []
            if spec.trim_silence:
                filters += build_filters(["trim_silence"])
            residual = spec.speed / (res.native_speed or 1.0)
            filters += atempo_chain(residual)
            filters += pitch_filters(spec.pitch - res.native_pitch)
            if spec.volume_db:
                filters.append(f"volume={spec.volume_db}dB")
            filters += build_filters(spec.effects)
            out = audio.tmp_wav("rvs_line_")
            if filters:
                audio.run_ffmpeg(["-i", str(raw), "-af", ",".join(filters), "-ac", "1",
                                  "-ar", str(audio.WORK_RATE), str(out)])
                raw.unlink(missing_ok=True)
            else:
                raw.replace(out)
            info = {"engine": res.engine, "engine_voice": res.voice, "voice": spec.name,
                    "duration": round(audio.duration(out), 3), "spec": spec}
            if errors:
                info["fallback_from"] = errors
            return out, info
        raise EngineError("All engines failed: " + " | ".join(errors))

    def speak(self, text: str, voice: str | None = None, *, out: str | None = None, engine: str | None = None,
              effects: Any = None, overrides: dict | None = None, normalize: bool = True,
              fmt: str = "mp3") -> dict:
        clip, info = self.render_line(text, voice, engine=engine, effects=effects, overrides=overrides)
        dst = self.output_path(out, text, fmt)
        final = clip
        if normalize:
            final = audio.tmp_wav("rvs_norm_")
            audio.loudnorm(clip, final, target_lufs=self.settings.target_lufs)
        audio.export(final, dst)
        spec: VoiceSpec = info.pop("spec")
        return {"path": str(dst), **info, "duration": round(audio.duration(dst), 3),
                "settings": {"speed": round(spec.speed, 3), "pitch": spec.pitch, "volume_db": spec.volume_db,
                             "effects": spec.effects}}

    # ── scripts ───────────────────────────────────────────────────────────
    def _render_segments(self, segments: list[Segment], engine: str | None, gap: float | None) -> tuple[list[dict], dict]:
        items: list[dict] = []
        cache: dict[tuple, tuple[Path, dict]] = {}
        engines_used: dict[str, int] = {}
        for seg in segments:
            if seg.kind != "speech":
                items.append({"kind": seg.kind, "duration": seg.duration, "beat": seg.beat})
                continue
            key = (seg.text, seg.voice, tuple(sorted(seg.overrides.items())))
            if key not in cache:
                cache[key] = self.render_line(seg.text, seg.voice, engine=engine, overrides=seg.overrides)
            path, info = cache[key]
            spec: VoiceSpec = info["spec"]
            engines_used[info["engine"]] = engines_used.get(info["engine"], 0) + 1
            pause_after = seg.pause_after if seg.pause_after is not None else (gap if gap is not None else spec.pause_after)
            items.append({"kind": "speech", "path": path, "duration": info["duration"], "text": seg.text,
                          "speaker": seg.speaker, "voice": seg.voice or spec.name, "engine": info["engine"],
                          "at": seg.at, "beat": seg.beat, "pause_before": seg.pause_before,
                          "pause_after": pause_after})
        return items, engines_used

    def render_script(self, script: str, *, out: str | None = None, cast: dict[str, str] | None = None,
                      default_voice: str | None = None, engine: str | None = None, align: str = "auto",
                      beats: list[float] | None = None, bpm: float | None = None, beat_offset: float = 0.0,
                      beat_every: int = 1, detect_beats_from_music: bool = False,
                      cues_srt: str | None = None, max_speedup: float = 1.25,
                      music: str | None = None, music_db: float = -18.0, duck_db: float = 10.0,
                      video: str | None = None, video_mode: str = "duck",
                      captions: bool = True, caption_words: int = 5, burn_captions: bool = False,
                      normalize: bool = True, fmt: str = "mp3", start_offset: float = 0.0) -> dict:
        """Render a (multi-speaker) script, align it, optionally add music / put it on a video."""
        parsed = parse_script(script, cast=cast, default_voice=default_voice or self.settings.default_voice,
                              library=self.library.data)
        if not parsed.speech:
            raise ValueError("script has no spoken lines")
        items, used = self._render_segments(parsed.segments, engine, parsed.gap)
        beat_info = None
        if bpm:
            beats = reels.beat_grid(bpm, beat_offset, 600, beat_every)
        elif detect_beats_from_music and music and not beats:
            beat_info = reels.detect_beats(music)
            beats = beat_info["beats"][::max(1, beat_every)]
        cues = None
        if cues_srt:
            cues = reels.parse_srt(read_text_or_path(cues_srt)[0])
        tl = reels.place(items, beats=beats, cues=cues, align=align,
                         default_gap=parsed.gap if parsed.gap is not None else 0.25,
                         max_speedup=max_speedup, start_offset=start_offset)
        return self._finish(tl, out=out, hint=parsed.speech[0].text, music=music, music_db=music_db,
                            duck_db=duck_db, video=video, video_mode=video_mode, captions=captions,
                            caption_words=caption_words, burn_captions=burn_captions, normalize=normalize,
                            fmt=fmt, extra={"cast": parsed.cast, "engines_used": used,
                                            "warnings": parsed.warnings + tl.warnings,
                                            **({"beat_detection": {k: beat_info[k] for k in ("bpm", "offset", "confidence")}} if beat_info else {})})

    def dub_srt(self, srt: str, *, voice: str | None = None, **kw: Any) -> dict:
        """Voice every subtitle cue at its timestamp (speeding lines up to fit when needed)."""
        text = read_text_or_path(srt)[0]
        cues = reels.parse_srt(text)
        if not cues:
            raise ValueError("no cues found in SRT")
        v = voice or self.settings.default_voice
        script = "\n".join(f"[{v}]: {c.text}" for c in cues)
        return self.render_script(script, cues_srt=text, align="cues", **kw)

    def narrate_document(self, source: str, *, voice: str | None = None, out: str | None = None,
                         engine: str | None = None, music: str | None = None, normalize: bool = True,
                         fmt: str = "mp3", captions: bool = False) -> dict:
        text, path = read_text_or_path(source)
        segs = markdown_to_segments(text, voice=voice or self.settings.default_voice)
        if not segs:
            raise ValueError("document has no narratable text")
        items, used = self._render_segments(segs, engine, None)
        tl = reels.place(items, align="sequential")
        return self._finish(tl, out=out or (path.stem if path else None), hint=segs[0].text,
                            music=music, music_db=-22.0, duck_db=8.0, video=None, video_mode="duck",
                            captions=captions, caption_words=8, burn_captions=False, normalize=normalize,
                            fmt=fmt, extra={"engines_used": used, "paragraphs": len(segs)})

    def _finish(self, tl: reels.Timeline, *, out, hint, music, music_db, duck_db, video, video_mode,
                captions, caption_words, burn_captions, normalize, fmt, extra: dict) -> dict:
        dst = self.output_path(out, hint, "mp4" if video else fmt)
        voice_wav = audio.tmp_wav("rvs_voice_")
        reels.render_timeline(tl, voice_wav)
        result: dict[str, Any] = {}
        srt_path = None
        if captions:
            srt_path = dst.with_suffix(".srt")
            reels.write_srt(tl.captions(max_words=caption_words), srt_path)
            result["captions"] = str(srt_path)
        target = self.settings.target_lufs if normalize else None
        if video:
            info = reels.mix_into_video(video, voice_wav, dst, mode=video_mode, music=music, music_db=music_db,
                                        duck_music_db=duck_db, target_lufs=target, captions_srt=srt_path,
                                        burn_captions=burn_captions)
            # keep a voice-only stem next to the video for re-edits
            stem = dst.with_name(dst.stem + "_voice.wav")
            audio.export(voice_wav, stem)
            result.update(info, voice_stem=str(stem))
        elif music:
            result.update(reels.mix(voice_wav, dst, music=music, music_db=music_db, duck_music_db=duck_db,
                                    target_lufs=target))
        else:
            final = voice_wav
            if normalize:
                final = audio.tmp_wav("rvs_norm_")
                audio.loudnorm(voice_wav, final, target_lufs=self.settings.target_lufs)
            audio.export(final, dst)
            result.update(path=str(dst), duration=round(audio.duration(dst), 3))
        result["lines"] = [{"start": p.start, "end": p.end, "speaker": p.speaker, "voice": p.voice,
                            "engine": p.engine, "text": p.text,
                            **({"sped_up": round(p.stretched, 3)} if p.stretched > 1 else {})}
                           for p in tl.placements]
        result.update(extra)
        result["reel_notes"] = reels.reel_report(result.get("duration", tl.end))
        voice_wav.unlink(missing_ok=True)
        return result

    # ── effects on existing audio ─────────────────────────────────────────
    def process_file(self, src: str, effects: Any, *, out: str | None = None, normalize: bool = False) -> dict:
        srcp = Path(src).expanduser()
        dst = self.output_path(out, srcp.stem + "-fx", srcp.suffix.lstrip(".") if srcp.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac", ".ogg") else "mp3")
        tmp = audio.tmp_wav()
        apply_effects(srcp, tmp, effects)
        if normalize:
            n = audio.tmp_wav()
            audio.loudnorm(tmp, n, target_lufs=self.settings.target_lufs)
            tmp = n
        audio.export(tmp, dst)
        return {"path": str(dst), "duration": round(audio.duration(dst), 3), "effects": effects}
