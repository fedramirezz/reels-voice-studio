"""OpenAI TTS engine (best at following free-text acting directions)."""

from __future__ import annotations

from pathlib import Path

from .. import audio
from ..models import VoiceSpec
from .base import Engine, EngineError, SynthResult, chunk_text

API = "https://api.openai.com/v1/audio/speech"
VOICES = ["alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer", "verse"]


class OpenAIEngine(Engine):
    name = "openai"
    label = "OpenAI TTS (cloud, follows acting directions)"
    needs_key = True

    def available(self) -> tuple[bool, str]:
        if not self.settings.openai_api_key:
            return False, "OPENAI_API_KEY not set"
        try:
            import httpx  # noqa: F401
        except ImportError:
            return False, "httpx not installed (pip install '.[openai]')"
        return True, f"ready (model {self.settings.openai_model})"

    def synthesize(self, text: str, spec: VoiceSpec, out_path: Path) -> SynthResult:
        ok, reason = self.available()
        if not ok:
            raise EngineError(reason)
        import httpx

        model = self.settings.openai_model
        voice = self.voice_for(spec, "sage")
        steerable = "gpt-4o" in model  # gpt-4o-*-tts take `instructions`; tts-1 takes `speed`
        native_speed = 1.0
        parts: list[Path] = []
        for i, chunk in enumerate(chunk_text(text, 4000)):
            body: dict = {"model": model, "input": chunk, "voice": voice, "response_format": "wav"}
            if steerable:
                direction = spec.instructions or ""
                if spec.speed >= 1.08:
                    direction += " Speak at a brisk, fast pace."
                elif spec.speed <= 0.92:
                    direction += " Speak slowly, leave space."
                if direction.strip():
                    body["instructions"] = direction.strip()
            else:
                native_speed = min(4.0, max(0.25, spec.speed))
                body["speed"] = native_speed
            r = httpx.post(API, headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                           json=body, timeout=180)
            if r.status_code != 200:
                raise EngineError(f"OpenAI HTTP {r.status_code}: {r.text[:300]}")
            part = out_path.with_name(f"{out_path.stem}_oa{i}.wav")
            part.write_bytes(r.content)
            parts.append(part)
        if len(parts) == 1:
            audio.to_work_wav(parts[0], out_path)
        else:
            audio.concat([audio.to_work_wav(p) for p in parts], out_path)
        for p in parts:
            p.unlink(missing_ok=True)
        return SynthResult(out_path, self.name, voice, native_speed=native_speed)

    def list_voices(self) -> list[dict]:
        return [{"voice_id": v, "name": v} for v in VOICES]
