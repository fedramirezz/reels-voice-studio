"""Free, offline engine using Kokoro-82M via kokoro-onnx (no API key, runs on CPU)."""

from __future__ import annotations

import threading
import urllib.request
from pathlib import Path

from .. import audio
from ..models import VoiceSpec
from .base import Engine, EngineError, SynthResult

MODEL_FILE = "kokoro-v1.0.onnx"
VOICES_FILE = "voices-v1.0.bin"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

# Kokoro voice prefix -> espeak language code
LANG_BY_PREFIX = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it",
                  "j": "ja", "p": "pt-br", "z": "cmn"}

_LOCK = threading.Lock()
_MODEL = None
_MODEL_DIR: Path | None = None


def download_models(target: Path, progress: bool = True) -> Path:
    """Fetch the ~330 MB Kokoro model + voice pack into `target` (one-time)."""
    target.mkdir(parents=True, exist_ok=True)
    for fname in (MODEL_FILE, VOICES_FILE):
        dst = target / fname
        if dst.exists() and dst.stat().st_size > 1_000_000:
            continue
        tmp = dst.with_suffix(dst.suffix + ".part")
        if progress:
            print(f"Downloading {fname} …", flush=True)
        urllib.request.urlretrieve(f"{RELEASE}/{fname}", tmp)
        tmp.rename(dst)
    return target


class LocalEngine(Engine):
    name = "local"
    label = "Kokoro (free, offline, no key)"

    def _paths(self) -> tuple[Path, Path]:
        d = self.settings.kokoro_dir
        return d / MODEL_FILE, d / VOICES_FILE

    def available(self) -> tuple[bool, str]:
        try:
            import kokoro_onnx  # noqa: F401
        except ImportError:
            return False, "kokoro-onnx not installed (pip install '.[local]')"
        model, voices = self._paths()
        if not (model.exists() and voices.exists()):
            return False, f"model files missing in {self.settings.kokoro_dir} (run `rvs download-local-model`)"
        return True, "ready (offline)"

    def _model(self):
        global _MODEL, _MODEL_DIR
        with _LOCK:
            if _MODEL is None or _MODEL_DIR != self.settings.kokoro_dir:
                from kokoro_onnx import Kokoro
                model, voices = self._paths()
                _MODEL = Kokoro(str(model), str(voices))
                _MODEL_DIR = self.settings.kokoro_dir
            return _MODEL

    def _style(self, kokoro, voice: str):
        """'af_heart' or a blend 'af_heart:0.6,am_adam:0.4'."""
        if "," not in voice and ":" not in voice:
            return voice
        import numpy as np
        total, mix = 0.0, None
        for part in voice.split(","):
            name, _, w = part.strip().partition(":")
            weight = float(w) if w else 1.0
            style = kokoro.get_voice_style(name.strip()) * weight
            mix = style if mix is None else mix + style
            total += weight
        return (mix / total).astype(np.float32)

    def synthesize(self, text: str, spec: VoiceSpec, out_path: Path) -> SynthResult:
        ok, reason = self.available()
        if not ok:
            raise EngineError(reason)
        kokoro = self._model()
        voice = self.voice_for(spec, "am_michael")
        first = voice.split(",")[0].split(":")[0].strip()
        known = set(kokoro.get_voices())
        for part in voice.split(","):
            n = part.split(":")[0].strip()
            if n not in known:
                raise EngineError(f"Unknown Kokoro voice '{n}'. Known: {', '.join(sorted(known))}")
        lang = LANG_BY_PREFIX.get(first[:1], "en-us")
        if spec.language and spec.language.lower() not in ("en", "en-us") and first[:1] in ("a", "b"):
            lang = spec.language.lower()
        native_speed = min(2.0, max(0.5, spec.speed))
        with _LOCK:
            samples, rate = kokoro.create(text, voice=self._style(kokoro, voice), speed=native_speed, lang=lang)
        raw = out_path.with_name(out_path.stem + "_kraw.wav")
        audio.write_wav(raw, samples, rate)
        audio.to_work_wav(raw, out_path)
        raw.unlink(missing_ok=True)
        return SynthResult(out_path, self.name, voice, native_speed=native_speed)

    def list_voices(self) -> list[dict]:
        ok, reason = self.available()
        if not ok:
            raise EngineError(reason)
        out = []
        for v in sorted(self._model().get_voices()):
            gender = {"f": "female", "m": "male"}.get(v[1:2], "?")
            out.append({"voice_id": v, "name": v, "language": LANG_BY_PREFIX.get(v[:1], "?"), "gender": gender})
        return out
