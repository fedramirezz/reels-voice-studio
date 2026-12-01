"""Runtime configuration, read from environment variables and an optional `.env` file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

_ENV_LOADED = False


def load_dotenv(path: str | os.PathLike | None = None) -> None:
    """Minimal `.env` loader (no dependency). Existing env vars always win."""
    global _ENV_LOADED
    candidates = [Path(path)] if path else [Path.cwd() / ".env", Path(__file__).resolve().parents[2] / ".env"]
    for candidate in candidates:
        if not candidate.is_file():
            continue
        for raw in candidate.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip().removeprefix("export ").strip()
            value = value.strip().strip('"').strip("'")
            if key and value and key not in os.environ:
                os.environ[key] = value
        break
    _ENV_LOADED = True


def _env(name: str, default: str | None = None) -> str | None:
    if not _ENV_LOADED:
        load_dotenv()
    value = os.environ.get(name)
    return value if value not in (None, "") else default


@dataclass
class Settings:
    elevenlabs_api_key: str | None = None
    openai_api_key: str | None = None
    default_engine: str = "auto"
    default_voice: str = "narrator"
    engine_order: list[str] = field(default_factory=lambda: ["elevenlabs", "openai", "local"])
    output_dir: Path = Path("output")
    library_path: Path = Path.home() / ".config" / "reels-voice-studio" / "library.json"
    kokoro_dir: Path = Path.home() / ".cache" / "reels-voice-studio" / "kokoro"
    elevenlabs_model: str = "eleven_multilingual_v2"
    openai_model: str = "gpt-4o-mini-tts"
    target_lufs: float = -14.0
    sample_rate: int = 44100

    @classmethod
    def from_env(cls) -> "Settings":
        s = cls()
        s.elevenlabs_api_key = _env("ELEVENLABS_API_KEY")
        s.openai_api_key = _env("OPENAI_API_KEY")
        s.default_engine = (_env("RVS_DEFAULT_ENGINE", "auto") or "auto").lower()
        s.default_voice = _env("RVS_DEFAULT_VOICE", "narrator") or "narrator"
        order = _env("RVS_ENGINE_ORDER")
        if order:
            s.engine_order = [e.strip().lower() for e in order.split(",") if e.strip()]
        s.output_dir = Path(_env("RVS_OUTPUT_DIR", "output") or "output").expanduser()
        lib = _env("RVS_LIBRARY_PATH")
        if lib:
            s.library_path = Path(lib).expanduser()
        kdir = _env("RVS_KOKORO_DIR")
        if kdir:
            s.kokoro_dir = Path(kdir).expanduser()
        s.elevenlabs_model = _env("ELEVENLABS_MODEL", s.elevenlabs_model) or s.elevenlabs_model
        s.openai_model = _env("OPENAI_TTS_MODEL", s.openai_model) or s.openai_model
        s.target_lufs = float(_env("RVS_TARGET_LUFS", str(s.target_lufs)) or s.target_lufs)
        return s


def get_settings() -> Settings:
    return Settings.from_env()
