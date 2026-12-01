import pytest

from reels_voice_studio.script import markdown_to_segments, parse_script, parse_time


def test_bracket_tag_with_styles_and_params():
    p = parse_script("[NARRATOR speed=1.08 pause_after=0.3s]: This is a hook.\n[STORYTELLER warm pitch=-1]: Hi.")
    a, b = p.speech
    assert a.speaker == "NARRATOR" and a.voice == "narrator"
    assert a.overrides == {"speed": "1.08"}
    assert a.pause_after == pytest.approx(0.3)
    assert b.voice == "warm_storyteller+warm"     # unique substring match on the speaker name
    assert b.overrides == {"pitch": "-1"}


def test_screenplay_style_and_continuation():
    p = parse_script("PIRATE (angry, pitch=-2): Who goes there?\nAnd stay out!")
    a, b = p.speech
    assert a.voice == "narrator+pirate+angry" and a.overrides == {"pitch": "-2"}
    assert b.speaker == "PIRATE" and b.voice == a.voice


def test_cast_directive_and_auto_cast():
    p = parse_script("@cast HOST = energetic_coach excited\n[HOST]: Go!\n[BOB]: Hi.\n[ALICE]: Hey.")
    host, bob, alice = p.speech
    assert host.voice == "energetic_coach+excited"
    assert bob.voice != alice.voice           # unknown speakers get distinct voices
    assert p.cast["BOB"] == bob.voice


def test_pauses_beats_and_inline_controls():
    p = parse_script("[A]: One. [pause 0.4s] Two.\n[beat]\n[pause=600ms]\n[A]: Three [beat +2] four.")
    kinds = [(s.kind, s.duration if s.kind == "pause" else s.beat) for s in p.segments if s.kind != "speech"]
    assert kinds == [("pause", 0.4), ("beat", "next"), ("pause", 0.6), ("beat", "+2")]
    assert [s.text for s in p.speech] == ["One.", "Two.", "Three", "four."]


def test_inline_style_switch_and_unknown_tag_warning():
    p = parse_script("[A]: Normal [whisper] secret [laughs] bit")
    assert p.speech[0].voice == "narrator"
    assert p.speech[1].voice.endswith("+whisper")
    assert any("laughs" in w for w in p.warnings)


def test_line_starting_with_modifier_is_style_not_speaker():
    p = parse_script("[HOST]: Hi\n[whisper] psst")
    assert p.speech[1].speaker == "HOST" and p.speech[1].voice.endswith("+whisper")


def test_timestamps():
    assert parse_time("00:03.2") == pytest.approx(3.2)
    assert parse_time("1:02:03.5") == pytest.approx(3723.5)
    assert parse_time("00:00:03,200") == pytest.approx(3.2)
    p = parse_script("@00:05.5 [A]: pinned\n[B at=7]: also pinned")
    assert [s.at for s in p.speech] == [5.5, 7.0]


def test_comments_gap_and_default():
    p = parse_script("# comment\n@default deep_narrator\n@gap 400ms\nHello there.")
    assert p.gap == pytest.approx(0.4)
    assert p.speech[0].voice == "deep_narrator"


def test_markdown_document():
    segs = markdown_to_segments("# Title\n\nSome **bold** [link](http://x).\n\n- item one\n```\ncode\n```\n")
    assert [s.text for s in segs] == ["Title.", "Some bold link.", "item one."]
