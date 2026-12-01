"""Composable audio effects compiled to an ffmpeg `-af` filter chain.

An effect step can be written as:
    "radio"                          -> defaults
    "reverb:wet=0.4,room=1.5"        -> named params
    "pitch:-3"                       -> single positional value (the effect's main param)
    {"name": "echo", "delay": 0.3}   -> dict form
Chains are lists of steps, or a string joined with "|" or ">":  "podcast_polish|reverb:wet=0.15".
"""

from __future__ import annotations

import functools
import math
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .. import audio

SR = audio.WORK_RATE


@functools.lru_cache(maxsize=None)
def _has_filter(name: str) -> bool:
    exe = shutil.which("ffmpeg")
    if not exe:
        return False
    proc = subprocess.run([exe, "-hide_banner", "-h", f"filter={name}"], capture_output=True, text=True)
    return proc.returncode == 0 and "Unknown filter" not in (proc.stdout + proc.stderr)


# ── primitive builders ─────────────────────────────────────────────────────────

def atempo_chain(factor: float) -> list[str]:
    """atempo accepts 0.5–2.0 per instance on older ffmpeg; chain for anything outside."""
    factor = max(0.25, min(4.0, float(factor)))
    if abs(factor - 1.0) < 1e-3:
        return []
    steps: list[str] = []
    while factor > 2.0:
        steps.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5:
        steps.append("atempo=0.5")
        factor /= 0.5
    steps.append(f"atempo={factor:.5f}")
    return steps


def pitch_filters(semitones: float, use_rubberband: bool | None = None) -> list[str]:
    if abs(semitones) < 1e-3:
        return []
    ratio = 2 ** (semitones / 12.0)
    if use_rubberband is None:
        use_rubberband = _has_filter("rubberband")
    if use_rubberband:
        return [f"rubberband=pitch={ratio:.5f}"]
    # Resample trick: raise the sample rate (pitch+tempo), resample back, then undo the tempo change.
    return [f"asetrate={int(SR * ratio)}", f"aresample={SR}", *atempo_chain(1.0 / ratio)]


def _reverb(wet: float = 0.3, room: float = 1.0) -> list[str]:
    wet = max(0.0, min(1.0, wet))
    room = max(0.2, min(4.0, room))
    delays = [int(d * room) for d in (37, 61, 97, 139, 199)]
    decays = [round(wet * k, 3) for k in (0.6, 0.5, 0.4, 0.3, 0.2)]
    return [f"aecho=0.9:{max(0.3, 1 - wet * 0.3):.2f}:{'|'.join(map(str, delays))}:{'|'.join(map(str, decays))}"]


def _softclip(amount: float = 0.3) -> list[str]:
    drive = 1 + 8 * max(0.0, min(1.0, amount))
    return [f"volume={drive:.2f}", "asoftclip=type=tanh", f"volume={1 / math.sqrt(drive):.3f}"]


ROBOTIZE = "afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75"
WHISPERIZE = ("afftfilt=real='hypot(re,im)*cos((random(0)*2-1)*2*3.14)'"
              ":imag='hypot(re,im)*sin((random(1)*2-1)*2*3.14)':win_size=128:overlap=0.8")
TRIM = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse")


@dataclass
class EffectDef:
    name: str
    description: str
    build: Callable[..., list[str]]
    params: dict[str, Any] = field(default_factory=dict)
    main: str | None = None   # parameter that a bare positional value maps to
    category: str = "fx"


EFFECTS: dict[str, EffectDef] = {}


def effect(name: str, description: str, category: str = "fx", main: str | None = None, **params: Any):
    def deco(fn: Callable[..., list[str]]):
        EFFECTS[name] = EffectDef(name, description, fn, params, main, category)
        return fn
    return deco


# ── core controls ─────────────────────────────────────────────────────────────
@effect("pitch", "Pitch shift in semitones (keeps timing).", "core", main="semitones", semitones=0.0)
def _pitch(semitones=0.0): return pitch_filters(float(semitones))

@effect("speed", "Time-stretch without changing pitch (1.1 = 10% faster).", "core", main="factor", factor=1.0)
def _speed(factor=1.0): return atempo_chain(float(factor))

@effect("volume", "Gain in dB.", "core", main="db", db=0.0)
def _volume(db=0.0): return [f"volume={float(db)}dB"] if float(db) else []

@effect("eq", "3-band EQ (dB) at 120 Hz / 1 kHz / 8 kHz.", "core", low=0.0, mid=0.0, high=0.0)
def _eq(low=0.0, mid=0.0, high=0.0):
    out = []
    if float(low): out.append(f"lowshelf=f=120:g={float(low)}")
    if float(mid): out.append(f"equalizer=f=1000:t=q:w=1:g={float(mid)}")
    if float(high): out.append(f"highshelf=f=8000:g={float(high)}")
    return out

@effect("bass_boost", "Low-shelf boost.", "core", main="db", db=4.0)
def _bass(db=4.0): return [f"lowshelf=f=110:g={float(db)}"]

@effect("treble_boost", "High-shelf boost for air/clarity.", "core", main="db", db=3.0)
def _treble(db=3.0): return [f"highshelf=f=7000:g={float(db)}"]

@effect("highpass", "Cut lows below freq (Hz).", "core", main="freq", freq=80)
def _hp(freq=80): return [f"highpass=f={float(freq)}"]

@effect("lowpass", "Cut highs above freq (Hz).", "core", main="freq", freq=8000)
def _lp(freq=8000): return [f"lowpass=f={float(freq)}"]

@effect("compress", "Dynamic range compression.", "core", threshold=-18.0, ratio=3.0, attack=10, release=120)
def _comp(threshold=-18.0, ratio=3.0, attack=10, release=120):
    return [f"acompressor=threshold={float(threshold)}dB:ratio={float(ratio)}:attack={float(attack)}:release={float(release)}:makeup=2"]

@effect("limiter", "Brickwall peak limiter.", "core", main="ceiling", ceiling=0.95)
def _lim(ceiling=0.95): return [f"alimiter=limit={float(ceiling)}:level=disabled"]

@effect("deesser", "Tame harsh S sounds.", "core", main="intensity", intensity=0.5)
def _deess(intensity=0.5): return [f"deesser=i={float(intensity)}"]

@effect("denoise", "Non-local-means noise reduction.", "core", main="strength", strength=0.00001)
def _denoise(strength=0.00001): return [f"anlmdn=s={float(strength)}"]

@effect("gate", "Noise gate to silence breaths/room tone.", "core", main="threshold", threshold=0.01)
def _gate(threshold=0.01): return [f"agate=threshold={float(threshold)}"]

@effect("trim_silence", "Trim leading/trailing silence (tight Reels pacing).", "timing")
def _trim(): return [TRIM]

@effect("pause_before", "Insert silence before the clip (seconds).", "timing", main="seconds", seconds=0.3)
def _pause_before(seconds=0.3): return [f"adelay={int(float(seconds) * 1000)}:all=1"] if float(seconds) > 0 else []

@effect("pause_after", "Insert silence after the clip (seconds).", "timing", main="seconds", seconds=0.3)
def _pause_after(seconds=0.3): return [f"apad=pad_dur={float(seconds)}"] if float(seconds) > 0 else []

@effect("fade_in", "Fade in (seconds).", "timing", main="seconds", seconds=0.05)
def _fade_in(seconds=0.05): return [f"afade=t=in:d={float(seconds)}"]

@effect("fade_out", "Fade out (seconds).", "timing", main="seconds", seconds=0.15)
def _fade_out(seconds=0.15): return ["areverse", f"afade=t=in:d={float(seconds)}", "areverse"]

@effect("reverse", "Play backwards.", "fx")
def _reverse(): return ["areverse"]

# ── polish presets ────────────────────────────────────────────────────────────
@effect("podcast_polish", "Broadcast chain: rumble cut, de-mud, presence, de-ess, compress, limit.", "polish")
def _podcast():
    return ["highpass=f=80", "equalizer=f=250:t=q:w=1:g=-2", "equalizer=f=3200:t=q:w=1:g=2.5",
            "deesser=i=0.4", "acompressor=threshold=-20dB:ratio=3:attack=5:release=100:makeup=2",
            "alimiter=limit=0.95:level=disabled"]

@effect("punch", "Fast compression + low-mid weight so lines hit hard on phone speakers.", "polish")
def _punch():
    return ["acompressor=threshold=-24dB:ratio=5:attack=2:release=60:makeup=3",
            "equalizer=f=150:t=q:w=1:g=2", "equalizer=f=4000:t=q:w=1:g=1.5"]

@effect("warmth", "Gentle low-mid warmth, softened top end.", "polish")
def _warmth():
    return ["equalizer=f=220:t=q:w=1:g=2", "highshelf=f=9000:g=-2"]

@effect("cinematic", "Big low end, subtle hall, glued compression.", "polish")
def _cinematic():
    return ["lowshelf=f=100:g=3", "acompressor=threshold=-20dB:ratio=3:attack=10:release=200:makeup=2",
            *_reverb(0.18, 1.6)]

@effect("phone_speaker_safe", "Boosts 1–4 kHz intelligibility for phone speakers.", "polish")
def _phone_safe():
    return ["highpass=f=120", "equalizer=f=2500:t=q:w=1.2:g=3"]

# ── spaces ────────────────────────────────────────────────────────────────────
@effect("reverb", "Room reverb (wet 0–1, room size 0.2–4).", "space", main="wet", wet=0.3, room=1.0)
def _rev(wet=0.3, room=1.0): return _reverb(float(wet), float(room))

@effect("echo", "Single slap/echo.", "space", main="delay", delay=0.25, decay=0.4)
def _echo(delay=0.25, decay=0.4): return [f"aecho=0.8:0.9:{int(float(delay) * 1000)}:{float(decay)}"]

@effect("cave", "Long cave echoes.", "space")
def _cave(): return ["aecho=0.8:0.7:280|560|840:0.5|0.33|0.2", "lowpass=f=6500"]

@effect("cathedral", "Huge stone cathedral.", "space")
def _cathedral(): return [*_reverb(0.6, 3.5), "aecho=0.8:0.6:900:0.25"]

@effect("stadium", "Big arena PA slap.", "space")
def _stadium(): return ["highpass=f=150", "aecho=0.8:0.7:110|230|420:0.45|0.3|0.2"]

@effect("bathroom", "Small tiled room.", "space")
def _bathroom(): return _reverb(0.45, 0.4)

@effect("underwater", "Muffled, wobbly underwater sound.", "space")
def _underwater(): return ["lowpass=f=550", "vibrato=f=3:d=0.25", "aecho=0.8:0.8:40:0.4"]

# ── devices ───────────────────────────────────────────────────────────────────
@effect("radio", "AM/FM broadcast radio.", "device")
def _radio(): return ["highpass=f=300", "lowpass=f=3500", "acompressor=threshold=-22dB:ratio=6:makeup=3"]

@effect("old_radio", "1940s crackly radio.", "device")
def _old_radio():
    return ["highpass=f=450", "lowpass=f=2800", "acrusher=bits=8:mode=log:mix=0.25", *_softclip(0.2)]

@effect("phone", "Telephone line.", "device")
def _phone(): return ["highpass=f=400", "lowpass=f=3400", "acrusher=bits=10:mode=log:mix=0.3", "volume=2dB"]

@effect("walkie_talkie", "Crunchy two-way radio.", "device")
def _walkie():
    return ["highpass=f=600", "lowpass=f=2600", "acrusher=bits=6:mode=log:mix=0.45", *_softclip(0.5), "volume=2dB"]

@effect("megaphone", "Bullhorn / megaphone.", "device")
def _megaphone(): return ["highpass=f=700", "lowpass=f=4500", *_softclip(0.6), "equalizer=f=1800:t=q:w=1:g=4"]

@effect("intercom", "PA / airplane intercom.", "device")
def _intercom(): return ["highpass=f=350", "lowpass=f=4000", *_reverb(0.15, 0.6)]

@effect("lofi", "Lo-fi bitcrushed tape.", "device")
def _lofi(): return ["highpass=f=200", "lowpass=f=4000", "acrusher=bits=8:mode=log:mix=0.35"]

# ── character fx ──────────────────────────────────────────────────────────────
@effect("robot", "Robotic monotone (FFT robotize).", "character")
def _robot(): return [ROBOTIZE, "highpass=f=100"]

@effect("whisperize", "Turn any voice into a breathy whisper.", "character")
def _whisperize(): return [WHISPERIZE, "highpass=f=200"]

@effect("chipmunk", "High, fast cartoon voice.", "character")
def _chip(): return [*pitch_filters(7.0), *atempo_chain(1.08)]

@effect("demon", "Distorted, cavernous demon (combine with pitch:-6).", "character")
def _demon(): return ["lowshelf=f=90:g=6", *_softclip(0.35), *_reverb(0.35, 1.8)]

@effect("ghost", "Ethereal, haunting ghost.", "character")
def _ghost(): return ["highpass=f=250", "flanger=delay=5:depth=4", "tremolo=f=5:d=0.3", *_reverb(0.55, 2.5)]

@effect("alien", "Warbling alien.", "character")
def _alien(): return ["vibrato=f=9:d=0.5", "flanger=delay=2:depth=6:speed=2"]

@effect("sparkle", "Bright shimmery fairy sparkle.", "character")
def _sparkle(): return ["highshelf=f=7000:g=4", "chorus=0.6:0.9:50|60:0.4|0.32:0.25|0.4:2|2.3", *_reverb(0.2, 0.8)]

@effect("dreamy", "Floaty chorus + soft reverb.", "character")
def _dreamy(): return ["chorus=0.5:0.9:50|60|40:0.4|0.32|0.3:0.25|0.4|0.3:2|2.3|1.3", "lowpass=f=9000", *_reverb(0.35, 1.5)]

@effect("eerie", "Subtle unsettling warble and dark space.", "character")
def _eerie(): return ["vibrato=f=1.5:d=0.15", "lowpass=f=7000", *_reverb(0.4, 2.0)]

@effect("distortion", "Soft-clip overdrive (amount 0–1).", "character", main="amount", amount=0.3)
def _dist(amount=0.3): return _softclip(float(amount))

@effect("flanger", "Jet-plane flanger.", "character")
def _flanger(): return ["flanger"]

@effect("chorus", "Doubled/chorused voice.", "character")
def _chorus(): return ["chorus=0.6:0.9:50|60:0.4|0.32:0.25|0.4:2|2.3"]

@effect("tremolo", "Amplitude wobble (freq Hz, depth 0–1).", "character", freq=6.0, depth=0.3)
def _trem(freq=6.0, depth=0.3): return [f"tremolo=f={float(freq)}:d={max(0.01, min(1.0, float(depth)))}"]

@effect("vibrato", "Pitch wobble (freq Hz, depth 0–1).", "character", freq=5.0, depth=0.3)
def _vib(freq=5.0, depth=0.3): return [f"vibrato=f={float(freq)}:d={max(0.01, min(1.0, float(depth)))}"]


# ── parsing / compilation ─────────────────────────────────────────────────────

class UnknownEffectError(ValueError):
    pass


def _coerce(v: Any) -> Any:
    if isinstance(v, str):
        s = v.strip().lower().removesuffix("db").removesuffix("ms").removesuffix("s").removesuffix("hz")
        try:
            return float(s)
        except ValueError:
            return v
    return v


def parse_step(step: Any) -> tuple[str, dict[str, Any]]:
    if isinstance(step, dict):
        params = {k: _coerce(v) for k, v in step.items() if k not in ("name", "effect")}
        name = str(step.get("name") or step.get("effect"))
    else:
        text = str(step).strip()
        name, _, arg = text.partition(":")
        params = {}
        if arg:
            for piece in arg.replace(";", ",").split(","):
                if not piece.strip():
                    continue
                if "=" in piece:
                    k, _, v = piece.partition("=")
                    params[k.strip()] = _coerce(v)
                else:
                    params["__main__"] = _coerce(piece)
    name = name.strip().lower().replace("-", "_").replace(" ", "_")
    if name not in EFFECTS:
        import difflib
        close = difflib.get_close_matches(name, list(EFFECTS), n=4, cutoff=0.5)
        raise UnknownEffectError(f"Unknown effect '{name}'." + (f" Did you mean: {', '.join(close)}?" if close else ""))
    if "__main__" in params:
        main = EFFECTS[name].main
        if not main:
            raise UnknownEffectError(f"Effect '{name}' takes no positional value.")
        params[main] = params.pop("__main__")
    unknown = set(params) - set(EFFECTS[name].params)
    if unknown:
        raise UnknownEffectError(f"Effect '{name}' has no parameter(s) {sorted(unknown)}; valid: {sorted(EFFECTS[name].params)}")
    return name, params


def normalize_chain(chain: Any) -> list[Any]:
    if chain is None or chain == "":
        return []
    if isinstance(chain, str):
        return [p for p in chain.replace(">", "|").split("|") if p.strip()]
    if isinstance(chain, dict):
        return [chain]
    return list(chain)


def build_filters(chain: Any) -> list[str]:
    filters: list[str] = []
    for step in normalize_chain(chain):
        name, params = parse_step(step)
        filters.extend(EFFECTS[name].build(**params))
    return filters


def build_filter_string(chain: Any) -> str:
    return ",".join(build_filters(chain))


def apply_effects(src: str | Path, dst: str | Path, chain: Any) -> Path:
    """Render `src` through the chain into `dst` (internal mono WAV unless dst has another extension)."""
    filters = build_filters(chain)
    args = ["-i", str(src)]
    if filters:
        args += ["-af", ",".join(filters)]
    args += ["-ac", "1", "-ar", str(SR), str(dst)]
    audio.run_ffmpeg(args)
    return Path(dst)


def list_effects() -> list[dict[str, Any]]:
    return [
        {"name": e.name, "category": e.category, "description": e.description,
         "params": e.params, **({"main_param": e.main} if e.main else {})}
        for e in EFFECTS.values()
    ]
