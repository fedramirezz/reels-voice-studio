"""Short-form (Reels / TikTok / Shorts) production helpers.

- beat grids from BPM, or beat detection from a music file
- SRT parsing/writing and burn-ready caption chunking
- timeline placement: sequential, snapped to beats, pinned to timestamps, or fitted into caption cues
- music-bed ducking under speech (sidechain compression)
- mixing narration into a video: replace / mix / duck the original audio
- loudness normalization to short-form targets (≈ -14 LUFS, -1 dBTP)
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import audio
from .effects import atempo_chain

PLATFORM_LIMITS = {"instagram_reels": 180.0, "tiktok": 600.0, "youtube_shorts": 180.0}
SWEET_SPOT = (7.0, 60.0)


# ── beats ─────────────────────────────────────────────────────────────────────

def beat_grid(bpm: float, offset: float = 0.0, duration: float = 180.0, every: int = 1) -> list[float]:
    """Beat times for a constant tempo. `every=2` -> every other beat, `every=4` -> once per bar."""
    if bpm <= 0:
        raise ValueError("bpm must be > 0")
    step = 60.0 / bpm * max(1, every)
    n = int(max(0.0, duration - offset) / step) + 1
    return [round(offset + i * step, 4) for i in range(n)]


def detect_beats(path: str | Path, min_bpm: float = 70, max_bpm: float = 180) -> dict:
    """Estimate tempo and beat positions of a music file (spectral-flux onset + autocorrelation).

    Good enough for snapping narration to a steady beat; for complex tracks pass `bpm`/`offset`
    yourself or give explicit beat times.
    """
    sr, hop, win = 22050, 512, 2048
    y = audio.read_pcm_mono(path, sr)
    if len(y) < win * 4:
        raise ValueError("audio too short for beat detection")
    frames = 1 + (len(y) - win) // hop
    idx = np.arange(win)[None, :] + hop * np.arange(frames)[:, None]
    spec = np.abs(np.fft.rfft(y[idx] * np.hanning(win), axis=1))
    spec = np.log1p(spec)
    flux = np.maximum(0.0, np.diff(spec, axis=0)).sum(axis=1)
    flux = np.concatenate([[0.0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")  # remove slow trend
    flux = np.maximum(flux, 0)
    if flux.max() <= 0:
        raise ValueError("no onsets found")
    flux /= flux.max()
    fps = sr / hop
    ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]
    lags = np.arange(len(ac))
    lo, hi = int(fps * 60 / max_bpm), int(fps * 60 / min_bpm)
    band = ac[lo:hi + 1]
    # mild preference for ~120 BPM to resolve half/double ambiguity
    bpms = 60 * fps / np.maximum(lags[lo:hi + 1], 1)
    weight = np.exp(-0.5 * (np.log2(bpms / 120.0) / 0.9) ** 2)
    best = int(np.argmax(band * weight)) + lo
    period = best
    # refine with parabolic interpolation
    if 1 <= best < len(ac) - 1:
        a, b, c = ac[best - 1], ac[best], ac[best + 1]
        denom = a - 2 * b + c
        period = best + (0.5 * (a - c) / denom if denom else 0.0)
    bpm = 60.0 * fps / period
    # phase: offset maximizing onset energy on the grid
    scores = []
    for ph in range(int(round(period))):
        pos = np.arange(ph, len(flux), period).astype(int)
        scores.append(flux[pos].sum() / max(1, len(pos)))
    phase = int(np.argmax(scores))
    # An onset first shows up in the frame whose window *ends* at it: shift by the window latency.
    beat_period = period / fps
    offset = (phase / fps + (win - hop / 2) / sr) % beat_period
    dur = len(y) / sr
    confidence = float(band.max() / (ac[0] + 1e-9))
    return {"bpm": round(float(bpm), 2), "offset": round(offset, 3), "duration": round(dur, 3),
            "beats": beat_grid(bpm, offset, dur), "confidence": round(confidence, 3)}


# ── captions / SRT ────────────────────────────────────────────────────────────

@dataclass
class Cue:
    start: float
    end: float
    text: str
    index: int = 0


def _fmt_ts(t: float) -> str:
    t = max(0.0, t)
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


_SRT_TIME = re.compile(r"(\d+:\d+:\d+[,.]\d+)\s*-->\s*(\d+:\d+:\d+[,.]\d+)")


def parse_srt(text: str) -> list[Cue]:
    from .script import parse_time
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = [ln for ln in block.strip().splitlines() if ln.strip()]
        for i, ln in enumerate(lines):
            m = _SRT_TIME.search(ln)
            if m:
                body = " ".join(lines[i + 1:]).strip()
                body = re.sub(r"<[^>]+>|\{[^}]+\}", "", body)
                if body:
                    cues.append(Cue(parse_time(m.group(1)), parse_time(m.group(2)), body, len(cues) + 1))
                break
    return cues


def write_srt(cues: list[Cue], path: str | Path) -> Path:
    out = []
    for i, c in enumerate(cues, 1):
        out.append(f"{i}\n{_fmt_ts(c.start)} --> {_fmt_ts(c.end)}\n{c.text}\n")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(out), encoding="utf-8")
    return p


def chunk_caption(text: str, start: float, end: float, max_words: int = 5, max_chars: int = 32) -> list[Cue]:
    """Split one spoken line into short, punchy caption cues timed by character share."""
    words = text.split()
    if not words:
        return []
    groups: list[list[str]] = [[]]
    for w in words:
        g = groups[-1]
        if g and (len(g) >= max_words or len(" ".join(g + [w])) > max_chars or g[-1][-1:] in ".!?,;:"):
            groups.append([w])
        else:
            g.append(w)
    total = sum(len(" ".join(g)) + 1 for g in groups)
    cues, t = [], start
    for g in groups:
        share = (len(" ".join(g)) + 1) / total
        nxt = t + (end - start) * share
        cues.append(Cue(round(t, 3), round(nxt, 3), " ".join(g)))
        t = nxt
    return cues


# ── timeline ──────────────────────────────────────────────────────────────────

@dataclass
class Placement:
    path: Path
    start: float
    end: float
    text: str = ""
    speaker: str | None = None
    voice: str = ""
    engine: str = ""
    stretched: float = 1.0


@dataclass
class Timeline:
    placements: list[Placement] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def end(self) -> float:
        return max((p.end for p in self.placements), default=0.0)

    def captions(self, max_words: int = 5, max_chars: int = 32, per_line: bool = False) -> list[Cue]:
        cues: list[Cue] = []
        for p in self.placements:
            if per_line:
                cues.append(Cue(round(p.start, 3), round(p.end, 3), p.text))
            else:
                cues.extend(chunk_caption(p.text, p.start, p.end, max_words, max_chars))
        return cues


def snap_to_beat(t: float, beats: list[float], tolerance: float = 0.06) -> float:
    for b in beats:
        if b >= t - tolerance:
            return b
    return t


def fit_clip(path: Path, factor: float) -> Path:
    """Speed a clip up by `factor` (> 1) without pitch change, to fit a cue window."""
    out = path.with_name(path.stem + "_fit.wav")
    audio.run_ffmpeg(["-i", str(path), "-af", ",".join(atempo_chain(factor)), "-ac", "1",
                      "-ar", str(audio.WORK_RATE), str(out)])
    return out


def place(items: list[dict], *, beats: list[float] | None = None, cues: list[Cue] | None = None,
          align: str = "auto", default_gap: float = 0.25, max_speedup: float = 1.25,
          start_offset: float = 0.0) -> Timeline:
    """Lay rendered items onto a timeline.

    Each item: {"kind": "speech"|"pause"|"beat", "path", "duration", "text", "speaker", "voice",
                "at", "beat", "pause_before", "pause_after", "engine"}
    align: "sequential" | "beats" (every line snaps to the next beat) | "cues" (line i -> cue i)
           | "auto" (cues if given, else explicit at/beat markers only)
    """
    beats = sorted(beats or [])
    tl = Timeline()
    mode = align
    if mode == "auto":
        mode = "cues" if cues else "sequential"
    t = start_offset
    pending_beat: str | int | None = None
    speech_i = 0
    for it in items:
        kind = it["kind"]
        if kind == "pause":
            t += float(it.get("duration", 0.5))
            continue
        if kind == "beat":
            pending_beat = it.get("beat", "next")
            continue
        path: Path = it["path"]
        dur = float(it["duration"])
        start = t + float(it.get("pause_before") or 0.0)
        stretched = 1.0
        beat_req = it.get("beat") or pending_beat
        pending_beat = None
        if it.get("at") is not None:
            start = float(it["at"]) + start_offset
        elif mode == "cues" and cues and speech_i < len(cues):
            cue = cues[speech_i]
            start = cue.start + start_offset
            window = cue.end - cue.start
            if window > 0 and dur > window * 1.02:
                factor = min(max_speedup, dur / window)
                if factor > 1.01:
                    path = fit_clip(path, factor)
                    dur = dur / factor
                    stretched = factor
                if dur > window + 0.05:
                    tl.warnings.append(f"cue {speech_i + 1}: line runs {dur - window:.2f}s past its cue "
                                       f"(max_speedup={max_speedup}). Shorten the text or raise max_speedup.")
        elif beat_req is not None and beats:
            start = _resolve_beat(beat_req, start, beats)
        elif mode == "beats" and beats:
            start = snap_to_beat(start, beats)
        if tl.placements and start < tl.placements[-1].end - 0.01 and it.get("at") is None and mode != "cues":
            start = tl.placements[-1].end
        if tl.placements and start < tl.placements[-1].end - 0.01:
            tl.warnings.append(f"line '{it.get('text', '')[:30]}…' overlaps the previous line by "
                               f"{tl.placements[-1].end - start:.2f}s")
        end = start + dur
        tl.placements.append(Placement(path, round(start, 4), round(end, 4), it.get("text", ""),
                                       it.get("speaker"), it.get("voice", ""), it.get("engine", ""), stretched))
        gap = it.get("pause_after")
        t = end + (default_gap if gap is None else float(gap))
        speech_i += 1
    if cues and mode == "cues" and speech_i != len(cues):
        tl.warnings.append(f"{speech_i} spoken lines vs {len(cues)} caption cues; extra ones were placed sequentially/ignored.")
    return tl


def _resolve_beat(req: str | int, t: float, beats: list[float]) -> float:
    if isinstance(req, int):
        return beats[min(len(beats), max(1, req)) - 1]
    nxt = next((i for i, b in enumerate(beats) if b >= t - 0.06), None)
    if nxt is None:
        return t
    if isinstance(req, str) and req.startswith("+"):
        nxt = min(len(beats) - 1, nxt + int(req[1:]))
    return beats[nxt]


def render_timeline(tl: Timeline, out: str | Path, tail: float = 0.3, min_duration: float = 0.0) -> Path:
    """Sum all placed clips into one mono WAV (numpy, no ffmpeg graph limits)."""
    rate = audio.WORK_RATE
    total = max(tl.end + tail, min_duration)
    buf = np.zeros(int(math.ceil(total * rate)) + 1, dtype=np.float32)
    for p in tl.placements:
        data, r = audio.read_wav(p.path)
        if r != rate:
            data, r = audio.read_wav(audio.to_work_wav(p.path))
        i = int(round(p.start * rate))
        if i >= len(buf):
            continue
        n = min(len(data), len(buf) - i)
        buf[i:i + n] += data[:n]
    peak = float(np.abs(buf).max()) if len(buf) else 0.0
    if peak > 0.99:  # overlapping lines: avoid clipping
        buf *= 0.99 / peak
    return audio.write_wav(out, buf, rate)


# ── mixing ────────────────────────────────────────────────────────────────────

def _duck_params(amount_db: float) -> str:
    """Approximate sidechain settings for `amount_db` of gain reduction under speech."""
    ratio = max(2.0, min(20.0, 1 + amount_db / 1.5))
    return f"threshold=0.015:ratio={ratio:.1f}:attack=15:release=450:knee=4:makeup=1"


def mix(voice: str | Path, out: str | Path, *, music: str | Path | None = None, music_db: float = -18.0,
        duck_music_db: float = 10.0, background: str | Path | None = None, background_mode: str = "duck",
        background_db: float = 0.0, duck_background_db: float = 12.0, voice_db: float = 0.0,
        voice_offset: float = 0.0, duration: float | None = None, tail: float = 1.0,
        music_fade_out: float = 1.5, target_lufs: float | None = -14.0, rate: int = 48000) -> dict:
    """Mix narration with an optional music bed and/or original background audio (stereo WAV out).

    background_mode: "duck" (lower original under voice), "mix" (keep level), "replace" (drop it).
    """
    vdur = audio.duration(voice)
    T = duration if duration else vdur + voice_offset + tail
    inputs = ["-i", str(voice)]
    use_bg = background is not None and background_mode != "replace" and audio.has_audio_stream(background)
    if use_bg:
        inputs += ["-i", str(background)]
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
    fmt = f"aformat=sample_fmts=fltp:sample_rates={rate}:channel_layouts=stereo"
    ducked = (1 if use_bg and background_mode == "duck" else 0) + (1 if music and duck_music_db > 0 else 0)
    parts = [f"[0:a]adelay={int(voice_offset * 1000)}:all=1,volume={voice_db}dB,apad,atrim=0:{T:.3f},{fmt}"
             + (f",asplit={ducked + 1}[v]" + "".join(f"[sc{i}]" for i in range(ducked)) if ducked else "[v]")]
    mix_in = ["[v]"]
    sc = 0
    idx = 1
    if use_bg:
        parts.append(f"[{idx}:a]volume={background_db}dB,apad,atrim=0:{T:.3f},{fmt}[bg0]")
        if background_mode == "duck":
            parts.append(f"[bg0][sc{sc}]sidechaincompress={_duck_params(duck_background_db)}[bg]")
            sc += 1
        else:
            parts.append("[bg0]anull[bg]")
        mix_in.append("[bg]")
        idx += 1
    if music:
        fade_st = max(0.0, T - music_fade_out)
        parts.append(f"[{idx}:a]atrim=0:{T:.3f},asetpts=N/SR/TB,volume={music_db}dB,{fmt},"
                     f"afade=t=in:d=0.4,afade=t=out:st={fade_st:.3f}:d={music_fade_out}[m0]")
        if duck_music_db > 0:
            parts.append(f"[m0][sc{sc}]sidechaincompress={_duck_params(duck_music_db)}[m]")
            sc += 1
        else:
            parts.append("[m0]anull[m]")
        mix_in.append("[m]")
    parts.append("".join(mix_in) + f"amix=inputs={len(mix_in)}:normalize=0:duration=first,"
                 "alimiter=limit=0.95:level=disabled[out]")
    raw = audio.tmp_wav("rvs_mix_")
    audio.run_ffmpeg([*inputs, "-filter_complex", ";".join(parts), "-map", "[out]",
                      "-t", f"{T:.3f}", "-ar", str(rate), "-ac", "2", "-c:a", "pcm_s16le", str(raw)])
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    final = raw
    if target_lufs is not None:
        final = audio.tmp_wav("rvs_norm_")
        audio.loudnorm(raw, final, target_lufs=target_lufs, stereo=True, rate=rate)
    if out.suffix.lower() == ".wav":
        Path(final).replace(out)
    else:
        audio.export(final, out)
    info = {"path": str(out), "duration": round(audio.duration(out), 3)}
    try:
        info["loudness"] = audio.measure_loudness(out)
    except audio.FFmpegError:
        pass
    for p in {raw, final}:
        Path(p).unlink(missing_ok=True)
    return info


def mix_into_video(video: str | Path, voice: str | Path, out: str | Path, *, mode: str = "duck",
                   music: str | Path | None = None, music_db: float = -18.0, duck_music_db: float = 10.0,
                   original_db: float = 0.0, duck_original_db: float = 12.0, voice_db: float = 0.0,
                   voice_offset: float = 0.0, target_lufs: float | None = -14.0,
                   captions_srt: str | Path | None = None, burn_captions: bool = False) -> dict:
    """Put narration on a video. mode: "duck" | "mix" | "replace". Video stream is copied untouched
    (re-encoded only when burning captions)."""
    if mode not in ("duck", "mix", "replace"):
        raise ValueError("mode must be duck, mix or replace")
    vdur = audio.duration(video)
    bed = audio.tmp_wav("rvs_bed_")
    info = mix(voice, bed, music=music, music_db=music_db, duck_music_db=duck_music_db,
               background=video if mode != "replace" else None, background_mode=mode,
               background_db=original_db, duck_background_db=duck_original_db, voice_db=voice_db,
               voice_offset=voice_offset, duration=vdur, target_lufs=target_lufs)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    args = ["-i", str(video), "-i", str(bed), "-map", "0:v:0", "-map", "1:a:0"]
    if burn_captions and captions_srt:
        style = ("FontName=Arial,FontSize=14,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                 "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=60")
        srt = str(captions_srt).replace("\\", "/").replace(":", "\\:").replace("'", r"\'")
        args += ["-vf", f"subtitles='{srt}':force_style='{style}'", "-c:v", "libx264", "-crf", "18",
                 "-preset", "medium", "-pix_fmt", "yuv420p"]
    else:
        args += ["-c:v", "copy"]
    args += ["-c:a", "aac", "-b:a", "192k", "-t", f"{vdur:.3f}", "-movflags", "+faststart", str(out)]
    audio.run_ffmpeg(args)
    bed.unlink(missing_ok=True)
    return {"path": str(out), "duration": round(vdur, 3), "mode": mode, "loudness": info.get("loudness")}


def reel_report(duration: float, platform: str | None = None) -> list[str]:
    notes = []
    if duration < SWEET_SPOT[0]:
        notes.append(f"Very short ({duration:.1f}s). Fine for loops, but most narrated Reels land at 7–60s.")
    if duration > SWEET_SPOT[1]:
        notes.append(f"{duration:.1f}s is long for short-form; consider trimming to under 60s for retention.")
    for name, limit in PLATFORM_LIMITS.items():
        if (platform is None or platform == name) and duration > limit:
            notes.append(f"Exceeds the {name.replace('_', ' ')} limit of {limit:.0f}s.")
    return notes
