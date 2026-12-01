import pytest

from reels_voice_studio.effects import (
    EFFECTS,
    UnknownEffectError,
    apply_effects,
    atempo_chain,
    build_filter_string,
    build_filters,
    normalize_chain,
    parse_step,
    pitch_filters,
)

from .conftest import needs_ffmpeg


def test_parse_step_forms():
    assert parse_step("radio") == ("radio", {})
    assert parse_step("pitch:-3") == ("pitch", {"semitones": -3.0})
    assert parse_step("reverb:wet=0.4,room=2") == ("reverb", {"wet": 0.4, "room": 2.0})
    assert parse_step({"name": "echo", "delay": "300ms"}) == ("echo", {"delay": 300.0})
    assert parse_step("pause_after:0.5s") == ("pause_after", {"seconds": 0.5})


def test_parse_errors():
    with pytest.raises(UnknownEffectError, match="reverb"):
        parse_step("reverbb")
    with pytest.raises(UnknownEffectError, match="no parameter"):
        parse_step("reverb:size=3")


def test_chain_string_forms():
    assert normalize_chain("podcast_polish|reverb:wet=0.1") == ["podcast_polish", "reverb:wet=0.1"]
    assert normalize_chain("a > b") == ["a ", " b"]
    assert normalize_chain(None) == []


def test_atempo_chain_ranges():
    assert atempo_chain(1.0) == []
    assert atempo_chain(3.0) == ["atempo=2.0", "atempo=1.50000"]
    assert atempo_chain(0.3) == ["atempo=0.5", "atempo=0.60000"]


def test_pitch_fallback_without_rubberband():
    f = pitch_filters(12, use_rubberband=False)
    assert f[0].startswith("asetrate=88200") and f[-1] == "atempo=0.50000"
    assert pitch_filters(0) == []


def test_build_filter_string_composes():
    s = build_filter_string(["highpass:120", "volume:-3", "fade_out:0.2"])
    assert s.startswith("highpass=f=120.0,volume=-3.0dB,areverse")


def test_effect_catalog_is_large_and_documented():
    assert len(EFFECTS) >= 45
    for e in EFFECTS.values():
        assert e.description and e.category
        build_filters([e.name])


@needs_ffmpeg
def test_every_effect_runs_through_ffmpeg(tmp_path):
    import numpy as np

    from reels_voice_studio import audio
    src = audio.write_wav(tmp_path / "in.wav", 0.3 * np.sin(np.linspace(0, 2000, 44100)), 44100)
    for name in EFFECTS:
        out = apply_effects(src, tmp_path / f"{name}.wav", [name])
        assert audio.duration(out) > 0.1, name
