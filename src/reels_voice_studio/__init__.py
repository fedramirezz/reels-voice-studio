"""Reels Voice Studio: voiceovers for short-form video, driven by Claude."""

from .models import VoiceSpec
from .presets import resolve_voice
from .studio import Studio

__version__ = "0.1.0"
__all__ = ["Studio", "VoiceSpec", "resolve_voice", "__version__"]
