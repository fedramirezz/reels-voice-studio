"""ElevenLabs engine (best overall quality, voice cloning)."""

from __future__ import annotations

from pathlib import Path

from .. import audio
from ..models import VoiceSpec
from .base import Engine, EngineError, SynthResult, chunk_text

API = "https://api.elevenlabs.io/v1"
DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzb"  # "George"


def _httpx():
    try:
        import httpx
    except ImportError as e:  # pragma: no cover
        raise EngineError("ElevenLabs needs httpx: pip install 'reels-voice-studio[elevenlabs]'") from e
    return httpx


class ElevenLabsEngine(Engine):
    name = "elevenlabs"
    label = "ElevenLabs (cloud, highest quality, cloning)"
    needs_key = True

    def available(self) -> tuple[bool, str]:
        if not self.settings.elevenlabs_api_key:
            return False, "ELEVENLABS_API_KEY not set"
        try:
            import httpx  # noqa: F401
        except ImportError:
            return False, "httpx not installed (pip install '.[elevenlabs]')"
        return True, f"ready (model {self.settings.elevenlabs_model})"

    def _headers(self) -> dict[str, str]:
        return {"xi-api-key": self.settings.elevenlabs_api_key or ""}

    def synthesize(self, text: str, spec: VoiceSpec, out_path: Path) -> SynthResult:
        ok, reason = self.available()
        if not ok:
            raise EngineError(reason)
        httpx = _httpx()
        voice_id = self.voice_for(spec, DEFAULT_VOICE)
        native_speed = min(1.2, max(0.7, spec.speed))  # ElevenLabs accepts 0.7–1.2
        settings = {
            "stability": 0.5 if spec.stability is None else spec.stability,
            "similarity_boost": 0.75 if spec.similarity is None else spec.similarity,
            "style": 0.0 if spec.style is None else spec.style,
            "use_speaker_boost": True if spec.speaker_boost is None else spec.speaker_boost,
            "speed": round(native_speed, 3),
        }
        parts: list[Path] = []
        prev = ""
        for i, chunk in enumerate(chunk_text(text, 4500)):
            body = {"text": chunk, "model_id": self.settings.elevenlabs_model, "voice_settings": settings}
            if prev:
                body["previous_text"] = prev[-500:]
            r = httpx.post(f"{API}/text-to-speech/{voice_id}", params={"output_format": "mp3_44100_128"},
                           headers=self._headers(), json=body, timeout=180)
            if r.status_code != 200:
                raise EngineError(f"ElevenLabs HTTP {r.status_code}: {r.text[:300]}")
            part = out_path.with_name(f"{out_path.stem}_el{i}.mp3")
            part.write_bytes(r.content)
            parts.append(part)
            prev = chunk
        if len(parts) == 1:
            audio.to_work_wav(parts[0], out_path)
        else:
            audio.concat([audio.to_work_wav(p) for p in parts], out_path)
        for p in parts:
            p.unlink(missing_ok=True)
        return SynthResult(out_path, self.name, voice_id, native_speed=native_speed)

    def list_voices(self) -> list[dict]:
        ok, reason = self.available()
        if not ok:
            raise EngineError(reason)
        httpx = _httpx()
        r = httpx.get(f"{API}/voices", headers=self._headers(), timeout=60)
        if r.status_code != 200:
            raise EngineError(f"ElevenLabs HTTP {r.status_code}: {r.text[:300]}")
        return [
            {"voice_id": v["voice_id"], "name": v.get("name"), "category": v.get("category"),
             "labels": v.get("labels", {})}
            for v in r.json().get("voices", [])
        ]

    def clone(self, name: str, files: list[Path], description: str = "", remove_noise: bool = True) -> str:
        """Instant voice clone. Callers MUST have verified consent first (see library.clone_voice)."""
        ok, reason = self.available()
        if not ok:
            raise EngineError(reason)
        httpx = _httpx()
        handles = [("files", (Path(f).name, Path(f).read_bytes())) for f in files]
        data = {"name": name, "description": description, "remove_background_noise": str(remove_noise).lower()}
        r = httpx.post(f"{API}/voices/add", headers=self._headers(), data=data, files=handles, timeout=300)
        if r.status_code != 200:
            raise EngineError(f"ElevenLabs clone failed HTTP {r.status_code}: {r.text[:300]}")
        return r.json()["voice_id"]
