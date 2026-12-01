"""Core data types: a fully-resolved voice and the modifier rules that stack on top of it."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from typing import Any

ENGINES = ("elevenlabs", "openai", "local")


@dataclass
class VoiceSpec:
    """Everything needed to render a line in a particular voice on any engine."""

    name: str = "narrator"
    description: str = ""
    category: str = "base"
    # Engine-specific voice identifiers. `local` may be a Kokoro blend: "af_heart:0.6,am_adam:0.4".
    voices: dict[str, str] = field(default_factory=dict)
    speed: float = 1.0            # 0.5 – 2.0 (native where the engine supports it, else time-stretched)
    pitch: float = 0.0            # semitones, applied as a formant-ish pitch shift after synthesis
    volume_db: float = 0.0
    effects: list[Any] = field(default_factory=list)   # effect chain, see effects/chain.py
    instructions: str = ""        # acting direction (OpenAI follows it; also shown to Claude)
    # ElevenLabs voice_settings
    stability: float | None = None
    similarity: float | None = None
    style: float | None = None
    speaker_boost: bool | None = None
    language: str = "en-us"
    pause_after: float = 0.25     # default gap after each line in scripts (seconds)
    trim_silence: bool = True     # trim leading/trailing silence for punchy Reels pacing
    tags: list[str] = field(default_factory=list)

    def copy(self) -> "VoiceSpec":
        return copy.deepcopy(self)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VoiceSpec":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: copy.deepcopy(v) for k, v in data.items() if k in known})


# Keys a modifier / override may set.
NUMERIC_ABS = {"speed", "pitch", "volume_db", "stability", "similarity", "style", "pause_after"}


def apply_modifier(spec: VoiceSpec, mod: dict[str, Any], *, label: str | None = None) -> VoiceSpec:
    """Stack a modifier onto a spec.

    Relative keys:   speed_mul, pitch_add, volume_add, pause_add
    Absolute keys:   speed, pitch, volume_db, stability, similarity, style, pause_after,
                     speaker_boost, trim_silence, language
    Lists/text:      effects (appended), instructions (appended), voices (merged/overridden)
    """
    out = spec.copy()
    for key, value in mod.items():
        if key == "speed_mul":
            out.speed *= float(value)
        elif key == "pitch_add":
            out.pitch += float(value)
        elif key == "volume_add":
            out.volume_db += float(value)
        elif key == "pause_add":
            out.pause_after = max(0.0, out.pause_after + float(value))
        elif key in NUMERIC_ABS:
            setattr(out, key, None if value is None else float(value))
        elif key in ("speaker_boost", "trim_silence"):
            setattr(out, key, bool(value))
        elif key == "language":
            out.language = str(value)
        elif key == "effects":
            out.effects = [*out.effects, *(value if isinstance(value, list) else [value])]
        elif key == "instructions":
            out.instructions = f"{out.instructions} {value}".strip() if out.instructions else str(value)
        elif key == "voices":
            out.voices = {**out.voices, **value}
        elif key in ("description", "category", "tags"):
            continue
    out.speed = min(2.0, max(0.5, out.speed))
    if label:
        out.name = f"{out.name}+{label}"
    return out
