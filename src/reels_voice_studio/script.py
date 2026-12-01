"""Script parsing: speakers, styles, parameters, pauses, beat markers and timestamps.

Supported syntax (one element per line; mix freely):

    @cast NARRATOR = deadpan_documentary          # map a speaker to any voice expression
    @cast COACH = energetic_coach+excited speed=1.1
    @default warm_storyteller                     # voice for lines with no speaker
    @gap 0.25                                     # default pause between lines (seconds)

    [NARRATOR speed=1.08 pause_after=0.3s]: This is a hook.
    [STORYTELLER warm pitch=-1]: Bare words after the speaker are styles/modifiers.
    PIRATE (angry, pitch=-2): Classic screenplay style works too.
    NARRATOR: Speaker names in CAPS without brackets.
    Just text continues with the previous speaker.

    [pause 0.6s]          explicit silence        (also [pause=600ms], [silence 1s], bare [pause])
    [beat]                next line starts on the next beat   ([beat 8] = on beat #8, [beat +2] = skip 2)
    @00:03.2 [HOST]: …    start this line at an absolute time (also at=3.2 inside the tag)

Inline: "Wait for it… [pause 0.8s] there it is." and "[whisper] secret part" switch style mid-line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .presets import BASE_VOICES, MODIFIERS, REELS_PROFILES, parse_param

SEGMENT_KEYS = {"pause_after", "pause_before", "pause", "gap", "at", "start", "beat"}
AUTO_CAST_POOL = ["narrator", "narrator_female", "young_male", "young_female", "deep_narrator",
                  "british_female", "friendly_guy", "friendly_gal", "british_narrator", "teacher",
                  "grandpa", "grandma", "aussie", "southern", "kid", "news_anchor"]


@dataclass
class Segment:
    kind: str                         # "speech" | "pause" | "beat"
    text: str = ""
    speaker: str | None = None
    voice: str | None = None          # voice expression, e.g. "narrator+excited"
    overrides: dict[str, Any] = field(default_factory=dict)
    at: float | None = None           # absolute start time (seconds)
    beat: str | int | None = None     # "next" | int beat index | "+N"
    pause_before: float = 0.0
    pause_after: float | None = None  # None -> voice default
    duration: float = 0.0             # for pauses
    line: int = 0


@dataclass
class ParsedScript:
    segments: list[Segment]
    cast: dict[str, str]
    default_voice: str
    gap: float | None
    warnings: list[str] = field(default_factory=list)

    @property
    def speech(self) -> list[Segment]:
        return [s for s in self.segments if s.kind == "speech"]


_TIME = re.compile(r"^(?:(\d+):)?(?:(\d+):)?(\d+(?:\.\d+)?)s?$")


def parse_time(value: str | float | int) -> float:
    """'3.2' / '3.2s' / '00:03.2' / '1:02:03.5' / '00:00:03,200' (SRT) -> seconds."""
    if isinstance(value, (int, float)):
        return float(value)
    v = value.strip().replace(",", ".")
    m = _TIME.match(v)
    if not m:
        raise ValueError(f"bad time value: {value!r}")
    a, b, c = m.groups()
    if a and b:
        return int(a) * 3600 + int(b) * 60 + float(c)
    if a:
        return int(a) * 60 + float(c)
    return float(c)


_PAUSE = re.compile(r"^\[(?:pause|silence|wait|break)(?:\s*[= ]\s*([\d.]+\s*(?:ms|s)?))?\]$", re.I)
_BEAT = re.compile(r"^\[beat(?:\s*[= ]\s*([+]?\d+))?\]$", re.I)
_AT = re.compile(r"^@\s*(\d[\d:.,]*s?)\s+(.*)$")
_BRACKET = re.compile(r"^\[([^\]]+)\]\s*:?\s*(.*)$")
_SCREENPLAY = re.compile(r"^([A-Z][A-Z0-9_ ]{0,30}?)\s*(?:\(([^)]*)\))?\s*:\s+(.+)$")
_INLINE = re.compile(r"\[(pause|silence|break|beat)(?:\s*[= ]\s*([+]?[\d.]+\s*(?:ms|s)?))?\]|\[([a-z_]+)\]", re.I)


def _dur(text: str | None, default: float) -> float:
    if not text:
        return default
    v = parse_param(text.replace(" ", ""))
    return float(v)


def _split_tag(tag: str) -> tuple[str, list[str], dict[str, str]]:
    """'NARRATOR warm speed=1.1, pitch=-2' -> ('NARRATOR', ['warm'], {'speed': '1.1', 'pitch': '-2'})."""
    tokens = [t for t in re.split(r"[\s,]+", tag.strip()) if t]
    if not tokens:
        return "", [], {}
    name = tokens[0]
    if "=" in name:
        name, tokens = "", tokens
    else:
        tokens = tokens[1:]
    styles, params = [], {}
    for t in tokens:
        if "=" in t:
            k, _, v = t.partition("=")
            params[k.strip().lower()] = v.strip()
        else:
            styles.append(t.strip("()"))
    return name, styles, params


def _is_voice(word: str) -> bool:
    w = word.lower()
    return w in REELS_PROFILES or w in BASE_VOICES


class _Caster:
    def __init__(self, cast: dict[str, str], default_voice: str):
        self.cast = {k.upper(): v for k, v in cast.items()}
        self.default_voice = default_voice
        self.auto: dict[str, str] = {}

    def voice_for(self, speaker: str | None, styles: list[str], library: dict | None) -> str:
        base: str | None = None
        if speaker:
            key = speaker.upper()
            lib = {k.lower() for k in (library or {})}
            low = speaker.lower()
            if key in self.cast:
                base = self.cast[key]
            elif low in lib or _is_voice(low):
                base = low
            elif low in MODIFIERS:
                base = f"{self.default_voice}+{low}"
            else:
                matches = [n for n in [*REELS_PROFILES, *BASE_VOICES] if low in n]
                if len(matches) == 1:
                    base = matches[0]
                else:
                    if key not in self.auto:
                        used = set(self.auto.values()) | set(self.cast.values())
                        pool = [v for v in AUTO_CAST_POOL if v not in used] or AUTO_CAST_POOL
                        self.auto[key] = pool[0]
                    base = self.auto[key]
        base = base or self.default_voice
        mods = []
        for s in styles:
            if _is_voice(s) and not mods and s.lower() not in MODIFIERS:
                base = s.lower()
            else:
                mods.append(s.lower())
        return "+".join([base, *mods])


def parse_script(text: str, cast: dict[str, str] | None = None, default_voice: str = "narrator",
                 library: dict | None = None) -> ParsedScript:
    cast = dict(cast or {})
    gap: float | None = None
    warnings: list[str] = []
    # First pass: directives (so @cast can appear anywhere)
    body: list[tuple[int, str]] = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        low = line.lower()
        if low.startswith("@cast"):
            m = re.match(r"@cast\s+([^=]+?)\s*=\s*(.+)$", line, re.I)
            if not m:
                warnings.append(f"line {i}: could not parse @cast")
                continue
            name, expr = m.group(1).strip(), m.group(2).strip()
            parts = expr.split()
            voice = parts[0] + "".join(f"+{p}" for p in parts[1:])
            cast[name] = voice
        elif low.startswith("@default"):
            default_voice = line.split(None, 1)[1].strip() if len(line.split()) > 1 else default_voice
        elif low.startswith("@gap"):
            gap = _dur(line.split(None, 1)[1] if len(line.split()) > 1 else None, 0.25)
        else:
            body.append((i, line))

    caster = _Caster(cast, default_voice)
    segments: list[Segment] = []
    current_speaker: str | None = None
    current_styles: list[str] = []
    current_params: dict[str, str] = {}

    for lineno, line in body:
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        at: float | None = None
        m = _AT.match(line)
        if m:
            at = parse_time(m.group(1))
            line = m.group(2).strip()
        if (pm := _PAUSE.match(line)):
            segments.append(Segment("pause", duration=_dur(pm.group(1), 0.5), line=lineno))
            continue
        if (bm := _BEAT.match(line)):
            val = bm.group(1)
            beat: str | int = "next" if not val else (val if val.startswith("+") else int(val))
            segments.append(Segment("beat", beat=beat, line=lineno))
            continue

        speaker_changed = False
        m2 = _BRACKET.match(line)
        if m2:
            inner = m2.group(1).strip()
            has_colon = line[m2.end(1) + 1:].lstrip().startswith(":")
            control = inner.split()[0].lower() in ("pause", "silence", "beat", "wait", "break")
            inline_style = inner.lower() in MODIFIERS and not has_colon  # "[whisper] text"
            if control or inline_style:
                m2 = None
        if m2:
            name, styles, params = _split_tag(m2.group(1))
            current_speaker, current_styles, current_params = (name or current_speaker), styles, params
            line = m2.group(2).strip()
            speaker_changed = True
        elif (m3 := _SCREENPLAY.match(line)):
            name = m3.group(1).strip().replace(" ", "_")
            _, styles, params = _split_tag("X " + (m3.group(2) or ""))
            current_speaker, current_styles, current_params = name, styles, params
            line = m3.group(3).strip()
            speaker_changed = True
        if not line:
            continue

        seg_params = {k: v for k, v in current_params.items() if k in SEGMENT_KEYS}
        voice_params = {k: v for k, v in current_params.items() if k not in SEGMENT_KEYS}
        if not speaker_changed:  # continuation lines keep the voice but not one-shot timing params
            seg_params = {k: v for k, v in seg_params.items() if k in ("pause_after", "gap", "pause")}

        # inline pauses / beats / style switches
        pieces: list[tuple[str, Any]] = []
        pos = 0
        inline_styles: list[str] = []
        for im in _INLINE.finditer(line):
            pre = line[pos:im.start()].strip()
            if pre:
                pieces.append(("text", (pre, list(inline_styles))))
            kw, val, style = im.group(1), im.group(2), im.group(3)
            if kw and kw.lower() == "beat":
                pieces.append(("beat", "next" if not val else (val if val.startswith("+") else int(float(val)))))
            elif kw:
                pieces.append(("pause", _dur(val, 0.5)))
            elif style and style.lower() in MODIFIERS:
                inline_styles.append(style.lower())
            elif style:
                warnings.append(f"line {lineno}: ignored unknown inline tag [{style}]")
            pos = im.end()
        tail = line[pos:].strip()
        if tail:
            pieces.append(("text", (tail, list(inline_styles))))

        first_speech = True
        for kind, val in pieces:
            if kind == "pause":
                segments.append(Segment("pause", duration=val, line=lineno))
            elif kind == "beat":
                segments.append(Segment("beat", beat=val, line=lineno))
            else:
                txt, extra = val
                voice = caster.voice_for(current_speaker, [*current_styles, *extra], library)
                seg = Segment("speech", text=txt, speaker=current_speaker, voice=voice,
                              overrides=dict(voice_params), line=lineno)
                if first_speech:
                    if at is not None:
                        seg.at = at
                    if "at" in seg_params or "start" in seg_params:
                        seg.at = parse_time(seg_params.get("at") or seg_params["start"])
                    if "beat" in seg_params:
                        b = seg_params["beat"]
                        seg.beat = "next" if b in ("", "next", "true") else (b if b.startswith("+") else int(float(b)))
                    if "pause_before" in seg_params:
                        seg.pause_before = _dur(seg_params["pause_before"], 0.0)
                    first_speech = False
                pa = seg_params.get("pause_after") or seg_params.get("gap") or seg_params.get("pause")
                if pa is not None:
                    seg.pause_after = _dur(pa, 0.25)
                segments.append(seg)

    resolved_cast = {**{k.upper(): v for k, v in cast.items()}, **caster.auto}
    return ParsedScript(segments, resolved_cast, default_voice, gap, warnings)


# ── documents ─────────────────────────────────────────────────────────────────
_MD_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_MD_EMPH = re.compile(r"(\*\*|__|\*|_|~~|`)")


def markdown_to_segments(md: str, voice: str = "narrator", paragraph_pause: float = 0.6,
                         heading_pause: float = 0.9) -> list[Segment]:
    """Turn a text/Markdown document into narratable speech segments."""
    segs: list[Segment] = []
    in_code = False
    para: list[str] = []

    def flush(pause: float = paragraph_pause) -> None:
        if para:
            text = " ".join(para).strip()
            if text:
                segs.append(Segment("speech", text=text, voice=voice, pause_after=pause))
            para.clear()

    for raw in md.splitlines():
        line = raw.rstrip()
        if line.strip().startswith("```"):
            in_code = not in_code
            flush()
            continue
        if in_code or re.match(r"^\s*(\|.*\||[-*_]{3,}|<[^>]+>)\s*$", line):
            continue
        if not line.strip():
            flush()
            continue
        h = re.match(r"^\s*#{1,6}\s+(.*)$", line)
        item = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$", line)
        clean = lambda s: _MD_EMPH.sub("", _MD_LINK.sub(r"\1", s)).strip()  # noqa: E731
        if h:
            flush()
            t = clean(h.group(1))
            if t:
                segs.append(Segment("speech", text=t if t[-1] in ".!?:" else t + ".", voice=voice,
                                    pause_after=heading_pause))
        elif item:
            flush()
            t = clean(item.group(1))
            if t:
                segs.append(Segment("speech", text=t if t[-1] in ".!?:;" else t + ".", voice=voice,
                                    pause_after=0.35))
        else:
            para.append(clean(line.lstrip("> ")))
    flush()
    return segs
