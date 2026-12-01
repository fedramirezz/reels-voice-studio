import pytest

from reels_voice_studio import audio
from reels_voice_studio.config import Settings

needs_ffmpeg = pytest.mark.skipif(not audio.has_ffmpeg(), reason="ffmpeg/ffprobe not installed")


@pytest.fixture
def settings(tmp_path):
    """Isolated settings: no API keys, mock engine, temp output + library."""
    s = Settings()
    s.elevenlabs_api_key = None
    s.openai_api_key = None
    s.default_engine = "mock"
    s.engine_order = ["mock"]
    s.output_dir = tmp_path / "out"
    s.library_path = tmp_path / "library.json"
    s.kokoro_dir = tmp_path / "no-kokoro"
    return s


@pytest.fixture
def studio(settings):
    from reels_voice_studio.studio import Studio
    return Studio(settings=settings, engine="mock")
