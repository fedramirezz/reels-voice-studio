import pytest

from reels_voice_studio.effects import build_filters
from reels_voice_studio.models import ENGINES
from reels_voice_studio.presets import (
    BASE_VOICES,
    MODIFIERS,
    REELS_PROFILES,
    UnknownVoiceError,
    list_presets,
    normalize_overrides,
    parse_param,
    resolve_voice,
)


def test_every_preset_maps_to_every_engine_and_valid_effects():
    for name in [*REELS_PROFILES, *BASE_VOICES]:
        spec = resolve_voice(name)
        assert set(ENGINES) <= set(spec.voices), name
        build_filters(spec.effects)  # raises on unknown effect


def test_every_modifier_stacks_on_every_profile():
    for name in REELS_PROFILES:
        for mod in MODIFIERS:
            spec = resolve_voice(f"{name}+{mod}")
            assert 0.5 <= spec.speed <= 2.0
            build_filters(spec.effects)


def test_reels_profile_inherits_base_and_applies_pacing():
    base = resolve_voice("friendly_guy")
    coach = resolve_voice("energetic_coach")
    assert coach.voices == base.voices
    assert coach.speed == pytest.approx(base.speed * 1.12)
    assert "punch" in coach.effects
    assert coach.category == "reels"


def test_modifier_stacking_is_cumulative():
    s = resolve_voice("narrator+excited+fast")
    assert s.speed == pytest.approx(1.0 * 1.12 * 1.15)
    assert s.name == "narrator+excited+fast"


def test_modifier_alone_uses_default_voice():
    s = resolve_voice("pirate")
    assert s.voices == resolve_voice("narrator").voices
    assert s.pitch == -1


def test_raw_engine_voice():
    s = resolve_voice("local:af_bella+whisper")
    assert s.voices["local"] == "af_bella"
    assert s.volume_db < 0


def test_overrides_and_inline_kv():
    s = resolve_voice("narrator", {"speed": "1.08", "pitch": "-2st", "fx": "radio|reverb:wet=0.2", "local": "bm_lewis"})
    assert s.speed == pytest.approx(1.08)
    assert s.pitch == -2
    assert s.effects == ["radio", "reverb:wet=0.2"]
    assert s.voices["local"] == "bm_lewis"
    s2 = resolve_voice("narrator+volume=-3dB")
    assert s2.volume_db == -3


def test_parse_param_units():
    assert parse_param("0.3s") == 0.3
    assert parse_param("300ms") == 0.3
    assert parse_param("-2") == -2.0
    assert parse_param("true") is True
    assert normalize_overrides({"pause": "0.5s"}) == {"pause_after": 0.5}


def test_unknown_voice_suggests():
    with pytest.raises(UnknownVoiceError, match="narrator"):
        resolve_voice("narator")
    with pytest.raises(UnknownVoiceError, match="excited"):
        resolve_voice("narrator+excitd")


def test_library_voice_takes_priority():
    lib = {"gary": resolve_voice("deadpan_documentary", {"pitch": -3}).to_dict()}
    assert resolve_voice("gary", library=lib).pitch == -3


def test_list_presets_categories():
    rows = list_presets()
    cats = {r["category"] for r in rows}
    assert {"reels", "base", "emotion", "character"} <= cats
    assert all(r["category"] == "reels" for r in list_presets("reels"))
    assert len(rows) >= 90
