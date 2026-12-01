"""Deterministic fake engine for tests and dry runs: one tone burst per word, no deps."""

from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np

from .. import audio
from ..models import VoiceSpec
from .base import Engine, SynthResult

RATE = 24000


def render_mock(text: str, voice: str, speed: float = 1.0) -> np.ndarray:
    base = 110 + (zlib.crc32(voice.encode()) % 200)
    words = text.split() or ["…"]
    chunks = []
    for w in words:
        dur = (0.12 + 0.035 * len(w)) / max(0.5, speed)
        t = np.arange(int(dur * RATE)) / RATE
        f = base * (1 + (zlib.crc32(w.encode()) % 7) / 20)
        env = np.minimum(1.0, np.minimum(t / 0.01, (dur - t) / 0.02).clip(0))
        chunks.append(0.4 * np.sin(2 * np.pi * f * t) * env)
        chunks.append(np.zeros(int(0.06 / max(0.5, speed) * RATE)))
    return np.concatenate(chunks).astype(np.float32)


class MockEngine(Engine):
    name = "mock"
    label = "Mock tones (tests / dry runs only)"

    def available(self) -> tuple[bool, str]:
        return True, "ready (test tones, not speech)"

    def synthesize(self, text: str, spec: VoiceSpec, out_path: Path) -> SynthResult:
        voice = spec.voices.get("local") or spec.name
        speed = min(2.0, max(0.5, spec.speed))
        raw = out_path.with_name(out_path.stem + "_mraw.wav")
        audio.write_wav(raw, render_mock(text, voice, speed), RATE)
        audio.to_work_wav(raw, out_path)
        raw.unlink(missing_ok=True)
        return SynthResult(out_path, self.name, voice, native_speed=speed)

    def list_voices(self) -> list[dict]:
        return [{"voice_id": "any", "name": "any (deterministic tone per voice)"}]
