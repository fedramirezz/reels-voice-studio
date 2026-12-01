"""Engine interface. Every engine turns (text, VoiceSpec) into an audio file."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..config import Settings
from ..models import VoiceSpec


class EngineError(RuntimeError):
    """Raised when an engine is unavailable or a request fails. Triggers fallback."""


@dataclass
class SynthResult:
    path: Path
    engine: str
    voice: str
    native_speed: float = 1.0   # speed the engine already applied; the studio stretches the rest
    native_pitch: float = 0.0


class Engine(ABC):
    name: str = "base"
    label: str = ""
    needs_key: bool = False

    def __init__(self, settings: Settings):
        self.settings = settings

    @abstractmethod
    def available(self) -> tuple[bool, str]:
        """(ok, reason). Must be cheap: no network calls."""

    @abstractmethod
    def synthesize(self, text: str, spec: VoiceSpec, out_path: Path) -> SynthResult:
        ...

    def list_voices(self) -> list[dict]:
        return []

    def voice_for(self, spec: VoiceSpec, default: str) -> str:
        return spec.voices.get(self.name) or default

    def info(self) -> dict:
        ok, reason = self.available()
        return {"engine": self.name, "label": self.label, "available": ok, "status": reason}


_SENT = re.compile(r"(?<=[.!?…])\s+")


def chunk_text(text: str, limit: int) -> list[str]:
    """Split long text on sentence boundaries into chunks under `limit` characters."""
    text = text.strip()
    if len(text) <= limit:
        return [text]
    chunks, cur = [], ""
    for sent in _SENT.split(text):
        while len(sent) > limit:  # pathological sentence: hard split on spaces
            cut = sent.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(sent[:cut].strip())
            sent = sent[cut:].strip()
        if len(cur) + len(sent) + 1 > limit and cur:
            chunks.append(cur)
            cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur:
        chunks.append(cur)
    return chunks
