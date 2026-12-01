"""Preset registry and voice resolution.

Resolution order for the first `+`-separated token:
  1. saved library voice   2. Reels profile   3. base voice
  4. raw engine voice ("local:af_bella", "openai:nova", "elevenlabs:<voice_id>")
  5. a modifier on its own (applied to the default narrator)
Every later token must be a modifier (emotion / character) or `key=value` override.
"""

from __future__ import annotations

import difflib
from typing import Any

from ..models import ENGINES, VoiceSpec, apply_modifier
from .modifiers import CHARACTERS, EMOTIONS, MODIFIERS
from .reels import REELS_PROFILES
from .voices import BASE_VOICES

__all__ = [
    "BASE_VOICES", "REELS_PROFILES", "MODIFIERS", "EMOTIONS", "CHARACTERS",
    "resolve_voice", "parse_param", "normalize_overrides", "list_presets", "UnknownVoiceError",
]

_SPEC_KEYS = set(VoiceSpec.__dataclass_fields__)  # type: ignore[attr-defined]


class UnknownVoiceError(KeyError):
    def __str__(self) -> str:  # KeyError quotes its message; keep it readable
        return str(self.args[0])


def _all_names(library: dict | None) -> list[str]:
    return [*(library or {}), *REELS_PROFILES, *BASE_VOICES, *MODIFIERS]


def _base_spec(name: str) -> VoiceSpec:
    data = dict(BASE_VOICES[name])
    spec = VoiceSpec.from_dict({k: v for k, v in data.items() if k in _SPEC_KEYS})
    spec.name = name
    return spec


def _profile_spec(name: str, library: dict | None) -> VoiceSpec:
    prof = REELS_PROFILES[name]
    spec = resolve_voice(prof["base"], library=library)
    spec = apply_modifier(spec, {k: v for k, v in prof.items() if k not in ("base", "best_for")})
    spec.name, spec.description, spec.category = name, prof.get("description", ""), "reels"
    spec.tags = [prof.get("best_for", "")] if prof.get("best_for") else []
    return spec


def parse_param(value: Any) -> Any:
    """'0.3s' -> 0.3, '300ms' -> 0.3, '-2' -> -2.0, 'true' -> True, 'radio|reverb' -> ['radio', 'reverb']."""
    if not isinstance(value, str):
        return value
    v = value.strip()
    low = v.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    try:
        if low.endswith("ms"):
            return float(low[:-2]) / 1000.0
        if low.endswith("s") and low[:-1].replace(".", "", 1).lstrip("+-").isdigit():
            return float(low[:-1])
        if low.endswith("db"):
            return float(low[:-2])
        if low.endswith("st"):
            return float(low[:-2])
        return float(v)
    except ValueError:
        pass
    if "|" in v:
        return [p for p in v.split("|") if p]
    return v


_ALIASES = {
    "volume": "volume_db", "vol": "volume_db", "gain": "volume_db", "rate": "speed", "tempo": "speed",
    "pause": "pause_after", "gap": "pause_after", "fx": "effects", "effect": "effects",
    "direction": "instructions", "acting": "instructions", "emotion": "instructions",
    "exaggeration": "style", "similarity_boost": "similarity", "lang": "language",
}


def normalize_overrides(overrides: dict[str, Any] | None) -> dict[str, Any]:
    """Map friendly keys to VoiceSpec fields and parse values. Unknown keys are kept for callers."""
    out: dict[str, Any] = {}
    for key, value in (overrides or {}).items():
        k = _ALIASES.get(key.lower(), key.lower())
        val = parse_param(value)
        if k == "effects" and isinstance(val, str):
            val = [val]
        if k in ENGINES:  # e.g. local=af_bella overrides just that engine's voice
            out.setdefault("voices", {})[k] = str(value)
            continue
        out[k] = val
    return out


def _apply_overrides(spec: VoiceSpec, overrides: dict[str, Any]) -> VoiceSpec:
    ov = normalize_overrides(overrides)
    mod: dict[str, Any] = {}
    for key, val in ov.items():
        if key == "effects":
            mod["effects"] = val
        elif key in _SPEC_KEYS or key in ("speed_mul", "pitch_add", "volume_add", "pause_add"):
            mod[key] = val
    return apply_modifier(spec, mod)


def resolve_voice(name: str | VoiceSpec | dict | None = None, overrides: dict[str, Any] | None = None,
                  *, library: dict[str, dict] | None = None, default: str = "narrator") -> VoiceSpec:
    """Turn 'energetic_coach+excited', a saved voice, or a raw engine voice into a VoiceSpec."""
    if isinstance(name, VoiceSpec):
        spec = name.copy()
    elif isinstance(name, dict):
        spec = VoiceSpec.from_dict(name)
    else:
        text = (name or default).strip()
        tokens = [t.strip() for t in text.replace(" + ", "+").split("+") if t.strip()]
        head, rest = tokens[0], tokens[1:]
        key = head.lower().replace("-", "_").replace(" ", "_")
        lib = {k.lower(): v for k, v in (library or {}).items()}
        if key in lib:
            spec = VoiceSpec.from_dict(lib[key])
        elif key in REELS_PROFILES:
            spec = _profile_spec(key, library)
        elif key in BASE_VOICES:
            spec = _base_spec(key)
        elif ":" in head and head.split(":", 1)[0].lower() in ENGINES:
            engine, vid = head.split(":", 1)
            spec = _base_spec(default if default in BASE_VOICES else "narrator")
            spec.voices = {**spec.voices, engine.lower(): vid}
            spec.name, spec.category = head, "engine"
        elif key in MODIFIERS:
            spec = _base_spec(default if default in BASE_VOICES else "narrator")
            rest = [head, *rest]
        else:
            close = difflib.get_close_matches(key, _all_names(library), n=5, cutoff=0.5)
            hint = f" Did you mean: {', '.join(close)}?" if close else ""
            raise UnknownVoiceError(f"Unknown voice '{head}'.{hint} Use list_voices to see all presets.")
        for tok in rest:
            if "=" in tok:
                k, _, v = tok.partition("=")
                spec = _apply_overrides(spec, {k: v})
                continue
            mkey = tok.lower().replace("-", "_")
            if mkey not in MODIFIERS:
                close = difflib.get_close_matches(mkey, list(MODIFIERS), n=4, cutoff=0.5)
                hint = f" Did you mean: {', '.join(close)}?" if close else ""
                raise UnknownVoiceError(f"Unknown modifier '{tok}'.{hint}")
            spec = apply_modifier(spec, MODIFIERS[mkey], label=mkey)
    if overrides:
        spec = _apply_overrides(spec, overrides)
    return spec


def list_presets(category: str | None = None, library: dict | None = None) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    cat = (category or "").lower()

    def add(name: str, kind: str, desc: str, extra: str = "") -> None:
        if not cat or cat in (kind, "all"):
            rows.append({"name": name, "category": kind, "description": desc, **({"best_for": extra} if extra else {})})

    for n, d in (library or {}).items():
        add(n, "saved", d.get("description", ""))
    for n, d in REELS_PROFILES.items():
        add(n, "reels", d["description"], d.get("best_for", ""))
    for n, d in BASE_VOICES.items():
        add(n, "base", d["description"])
    for n, d in EMOTIONS.items():
        add(n, "emotion", d.get("instructions", "pacing modifier"))
    for n, d in CHARACTERS.items():
        add(n, "character", d.get("instructions", "effect: " + ", ".join(map(str, d.get("effects", [])))))
    return rows
