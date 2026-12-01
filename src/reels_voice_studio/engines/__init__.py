"""Engine registry and fallback selection.

Order when `engine="auto"`: RVS_ENGINE_ORDER (default elevenlabs → openai → local), skipping any
engine that is not configured. When an engine is requested explicitly it is tried first; the
others follow only if `fallback=True`.
"""

from __future__ import annotations

from ..config import Settings, get_settings
from .base import Engine, EngineError, SynthResult, chunk_text
from .elevenlabs_engine import ElevenLabsEngine
from .local_engine import LocalEngine, download_models
from .mock_engine import MockEngine
from .openai_engine import OpenAIEngine

ENGINE_CLASSES: dict[str, type[Engine]] = {
    "elevenlabs": ElevenLabsEngine,
    "openai": OpenAIEngine,
    "local": LocalEngine,
    "mock": MockEngine,
}
ALIASES = {"eleven": "elevenlabs", "11labs": "elevenlabs", "el": "elevenlabs", "oai": "openai",
           "kokoro": "local", "offline": "local", "free": "local", "test": "mock"}

__all__ = ["Engine", "EngineError", "SynthResult", "chunk_text", "ENGINE_CLASSES", "get_engine",
           "engine_chain", "engines_info", "download_models"]


def canonical(name: str) -> str:
    n = (name or "auto").strip().lower()
    return ALIASES.get(n, n)


def get_engine(name: str, settings: Settings | None = None) -> Engine:
    n = canonical(name)
    if n not in ENGINE_CLASSES:
        raise EngineError(f"Unknown engine '{name}'. Choose from: auto, {', '.join(ENGINE_CLASSES)}")
    return ENGINE_CLASSES[n](settings or get_settings())


def engine_chain(requested: str | None = None, settings: Settings | None = None,
                 fallback: bool = True) -> list[Engine]:
    """Engines to try, in order, keeping only those that are available."""
    settings = settings or get_settings()
    req = canonical(requested or settings.default_engine)
    order = [canonical(e) for e in settings.engine_order if canonical(e) in ENGINE_CLASSES]
    if req == "auto":
        names = order
    else:
        if req not in ENGINE_CLASSES:
            raise EngineError(f"Unknown engine '{requested}'. Choose from: auto, {', '.join(ENGINE_CLASSES)}")
        names = [req] + ([n for n in order if n != req] if fallback else [])
    engines = [get_engine(n, settings) for n in names]
    usable = [e for e in engines if e.available()[0]]
    if not usable:
        details = "; ".join(f"{e.name}: {e.available()[1]}" for e in engines)
        raise EngineError(
            "No TTS engine is available. " + details +
            ". Set ELEVENLABS_API_KEY or OPENAI_API_KEY, or install the free offline engine: "
            "pip install '.[local]' && rvs download-local-model"
        )
    return usable


def engines_info(settings: Settings | None = None) -> list[dict]:
    settings = settings or get_settings()
    return [get_engine(n, settings).info() for n in ENGINE_CLASSES]
