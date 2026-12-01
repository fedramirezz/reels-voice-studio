"""MCP server: lets Claude (Claude Code, Claude Desktop, any MCP client) drive the studio.

Run:  rvs-mcp      (or: python -m reels_voice_studio.mcp_server)
"""

from __future__ import annotations

import functools
from typing import Any

from . import audio, reels
from .effects import list_effects as _list_effects
from .engines import engines_info, get_engine
from .library import audition
from .library import clone_voice as _clone
from .presets import list_presets
from .studio import Studio

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore[no-redef]
    from mcp.server.fastmcp.exceptions import ToolError  # type: ignore[no-redef]

INSTRUCTIONS = """Reels Voice Studio: text-to-speech, voice design and audio mixing for short-form video.
Workflow: list_voices -> (audition_voices) -> speak / render_script -> mix_reel.
Voices are expressions: a preset ('energetic_coach'), stacked modifiers ('warm_storyteller+nostalgic+whisper'),
a saved voice, or a raw engine voice ('local:af_bella', 'openai:nova', 'elevenlabs:<voice_id>').
Engines: elevenlabs, openai, local (free/offline), or auto (first available). Outputs default to ./output.
Always tell the user the output file paths. Never clone a voice without the speaker's explicit consent."""

mcp = _Server("reels-voice-studio", instructions=INSTRUCTIONS)


def tool(fn):
    """Register a tool whose errors reach Claude as readable messages (e.g. 'Did you mean …?')."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ToolError:
            raise
        except Exception as e:
            raise ToolError(f"{type(e).__name__}: {e}") from e
    return mcp.tool()(wrapper)


def _studio(engine: str | None = None) -> Studio:
    return Studio(engine=engine or None)


def _clean(d: Any) -> Any:
    if isinstance(d, dict):
        return {k: _clean(v) for k, v in d.items() if k != "spec"}
    if isinstance(d, list):
        return [_clean(v) for v in d]
    return d


def _overrides(speed, pitch, volume_db, instructions, stability=None, style=None, pause_after=None,
               engine_voices=None) -> dict:
    o: dict[str, Any] = {}
    for k, v in (("speed", speed), ("pitch", pitch), ("volume_db", volume_db), ("instructions", instructions),
                 ("stability", stability), ("style", style), ("pause_after", pause_after)):
        if v is not None and v != "":
            o[k] = v
    for eng, vid in (engine_voices or {}).items():
        o[eng] = vid
    return o


@tool
def list_engines() -> list[dict]:
    """Show which TTS engines are configured (ElevenLabs, OpenAI, local Kokoro) and the fallback order."""
    s = _studio()
    return [*engines_info(s.settings), {"fallback_order": s.settings.engine_order, "default": s.settings.default_engine}]


@tool
def list_voices(category: str = "", engine: str = "") -> list[dict]:
    """List voice presets. category: reels | base | emotion | character | saved | all.
    If `engine` is set (elevenlabs/openai/local), list that engine's raw voices instead
    (usable as 'local:<id>', 'openai:<id>', 'elevenlabs:<voice_id>')."""
    s = _studio()
    if engine:
        return get_engine(engine, s.settings).list_voices()
    return list_presets(category or None, s.library.data)


@tool
def describe_voice(voice: str) -> dict:
    """Resolve a voice expression (e.g. 'dramatic_reveal+whisper') and show its full settings."""
    return _studio().resolve(voice).to_dict()


@tool
def speak(text: str, voice: str = "", engine: str = "", effects: list[str] | None = None,
          speed: float | None = None, pitch: float | None = None, volume_db: float | None = None,
          instructions: str = "", stability: float | None = None, style: float | None = None,
          output: str = "", format: str = "mp3", normalize: bool = True) -> dict:
    """Generate speech for a hook, line or paragraph.
    effects: e.g. ["podcast_polish", "reverb:wet=0.2", "pitch:-2"] (see list_effects).
    speed 0.5–2.0, pitch in semitones, volume_db in dB, instructions = acting direction.
    output: file name or path (default ./output/<timestamp>_<text>.mp3)."""
    s = _studio(engine)
    ov = _overrides(speed, pitch, volume_db, instructions, stability, style)
    return _clean(s.speak(text, voice or None, out=output or None, effects=effects, overrides=ov,
                          normalize=normalize, fmt=format))


@tool
def render_script(script: str, cast: dict[str, str] | None = None, default_voice: str = "", engine: str = "",
                  align: str = "auto", beats: list[float] | None = None, bpm: float | None = None,
                  beat_offset: float = 0.0, beat_every: int = 1, detect_beats_from_music: bool = False,
                  cues_srt: str = "", max_speedup: float = 1.25, music: str = "", music_db: float = -18.0,
                  duck_db: float = 10.0, video: str = "", video_mode: str = "duck", captions: bool = True,
                  caption_words: int = 5, burn_captions: bool = False, output: str = "",
                  format: str = "mp3") -> dict:
    """Render a multi-line / multi-speaker script into one voiceover (optionally with music or onto a video).

    Script syntax:  [NARRATOR speed=1.08 pause_after=0.3s]: Hook line.   [COACH excited]: Let's go!
      PIRATE (angry, pitch=-2): Arr.   [pause 0.5s]   [beat]   @00:03.2 [HOST]: pinned line
      @cast HOST = energetic_coach+excited     inline: "Wait… [pause 0.6s] now."  "[whisper] quiet part"
    align: auto | sequential | beats (snap each line to the next beat) | cues (line i -> SRT cue i).
    Beat sources: beats=[...seconds], or bpm (+beat_offset, beat_every=2 for half-time), or
    detect_beats_from_music=true. music is ducked by duck_db under speech. video_mode: duck | mix | replace.
    Writes an .srt of short captions next to the output when captions=true."""
    s = _studio(engine)
    return _clean(s.render_script(
        script, out=output or None, cast=cast, default_voice=default_voice or None, engine=engine or None,
        align=align, beats=beats, bpm=bpm, beat_offset=beat_offset, beat_every=beat_every,
        detect_beats_from_music=detect_beats_from_music, cues_srt=cues_srt or None, max_speedup=max_speedup,
        music=music or None, music_db=music_db, duck_db=duck_db, video=video or None, video_mode=video_mode,
        captions=captions, caption_words=caption_words, burn_captions=burn_captions, fmt=format))


@tool
def dub_subtitles(srt: str, voice: str = "", engine: str = "", video: str = "", video_mode: str = "duck",
                  music: str = "", max_speedup: float = 1.25, output: str = "") -> dict:
    """Voice every cue of an .srt file (path or raw SRT text) at its timestamp; lines that run long are
    sped up (up to max_speedup) to fit. Optionally put the result on `video`."""
    s = _studio(engine)
    return _clean(s.dub_srt(srt, voice=voice or None, engine=engine or None, video=video or None,
                            video_mode=video_mode, music=music or None, max_speedup=max_speedup,
                            out=output or None, captions=False))


@tool
def narrate_document(source: str, voice: str = "", engine: str = "", music: str = "", output: str = "",
                     format: str = "mp3") -> dict:
    """Narrate a .txt/.md file (path) or raw text. Markdown headings, lists and links are cleaned up."""
    s = _studio(engine)
    return _clean(s.narrate_document(source, voice=voice or None, out=output or None, engine=engine or None,
                                     music=music or None, fmt=format))


@tool
def audition_voices(text: str, voices: list[str], engine: str = "", announce: bool = True) -> dict:
    """A/B test: render the same line in several voices. Returns one file per take plus a combined
    file ('Take 1… Take 2…') so the user can listen and pick."""
    s = _studio(engine)
    return audition(s, text, voices, engine=engine or None, announce=announce)


@tool
def save_voice(name: str, base: str = "narrator", speed: float | None = None, pitch: float | None = None,
               volume_db: float | None = None, effects: list[str] | None = None, instructions: str = "",
               stability: float | None = None, style: float | None = None, pause_after: float | None = None,
               engine_voices: dict[str, str] | None = None, description: str = "") -> dict:
    """Save a tweaked voice under a new name for reuse (e.g. base='deadpan_documentary+tired', pitch=-1).
    engine_voices pins exact engine voices: {"local": "bm_george", "openai": "onyx", "elevenlabs": "<id>"}.
    Absolute values replace the base's; effects are appended."""
    s = _studio()
    ov = _overrides(speed, pitch, volume_db, instructions, stability, style, pause_after, engine_voices)
    if effects:
        ov["effects"] = effects
    spec = s.library.save(name, base, ov, description=description)
    return {"saved": spec.name, "library": str(s.library.path), "voice": spec.to_dict()}


@tool
def delete_voice(name: str) -> dict:
    """Delete a saved custom voice."""
    return {"deleted": _studio().library.delete(name)}


@tool
def list_effects() -> list[dict]:
    """All audio effects (core, timing, polish, space, device, character) and their parameters."""
    return _list_effects()


@tool
def apply_effects(input: str, effects: list[str], output: str = "", normalize: bool = False) -> dict:
    """Run an existing audio file through an effects chain, e.g. ["walkie_talkie"] or
    ["pitch:-4", "reverb:wet=0.4,room=2"]."""
    return _studio().process_file(input, effects, out=output or None, normalize=normalize)


@tool
def mix_reel(voice_audio: str, output: str = "", music: str = "", music_db: float = -18.0,
             duck_db: float = 10.0, video: str = "", video_mode: str = "duck", original_db: float = 0.0,
             duck_original_db: float = 12.0, voice_offset: float = 0.0, normalize: bool = True,
             captions_srt: str = "", burn_captions: bool = False) -> dict:
    """Mix an existing voiceover with a music bed (auto-ducked under speech) and/or onto a video.
    video_mode: duck (lower original audio under voice) | mix | replace. Loudness -> -14 LUFS."""
    s = _studio()
    target = s.settings.target_lufs if normalize else None
    if video:
        dst = s.output_path(output or None, "reel", "mp4")
        return reels.mix_into_video(video, voice_audio, dst, mode=video_mode, music=music or None,
                                    music_db=music_db, duck_music_db=duck_db, original_db=original_db,
                                    duck_original_db=duck_original_db, voice_offset=voice_offset,
                                    target_lufs=target, captions_srt=captions_srt or None,
                                    burn_captions=burn_captions)
    dst = s.output_path(output or None, "reel-mix", "mp3")
    return reels.mix(voice_audio, dst, music=music or None, music_db=music_db, duck_music_db=duck_db,
                     voice_offset=voice_offset, target_lufs=target)


@tool
def detect_beats(music: str) -> dict:
    """Estimate BPM and beat times of a music file so lines can land on the beat."""
    info = reels.detect_beats(music)
    info["beats"] = info["beats"][:64]
    return info


@tool
def measure_loudness(path: str) -> dict:
    """Integrated loudness (LUFS), true peak and duration of a file. Reels/TikTok target ≈ -14 LUFS."""
    return {**audio.measure_loudness(path), "duration": round(audio.duration(path), 3)}


@tool
def clone_voice(name: str, sample_files: list[str], consent: bool = False, consent_statement: str = "",
                description: str = "") -> dict:
    """Clone a voice on ElevenLabs from clean speech samples. REQUIRES the speaker's explicit permission:
    ask the user first, then pass consent=true and a consent_statement naming who consented."""
    return _clone(_studio(), name, sample_files, consent=consent, consent_statement=consent_statement,
                  description=description)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
