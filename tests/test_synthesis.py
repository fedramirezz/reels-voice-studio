"""Offline synthesis, fallback, rendering and mixing, using the mock engine (no keys, no model)."""

import numpy as np
import pytest

from reels_voice_studio import audio, reels
from reels_voice_studio.engines import EngineError, engine_chain, get_engine
from reels_voice_studio.engines.base import chunk_text
from reels_voice_studio.library import audition, clone_voice

from .conftest import needs_ffmpeg


def test_engine_chain_explicit_and_fallback(settings):
    assert [e.name for e in engine_chain("mock", settings)] == ["mock"]
    settings.engine_order = ["elevenlabs", "openai", "mock"]
    assert [e.name for e in engine_chain("auto", settings)] == ["mock"]  # unconfigured engines skipped
    settings.engine_order = ["elevenlabs", "openai"]
    with pytest.raises(EngineError, match="No TTS engine"):
        engine_chain("auto", settings)
    with pytest.raises(EngineError, match="Unknown engine"):
        engine_chain("nope", settings)


def test_engine_availability_reports_missing_keys(settings):
    assert get_engine("elevenlabs", settings).available() == (False, "ELEVENLABS_API_KEY not set")
    assert get_engine("openai", settings).available()[0] is False
    assert get_engine("kokoro", settings).name == "local"


def test_chunk_text():
    text = "One sentence here. " * 50
    chunks = chunk_text(text, 100)
    assert all(len(c) <= 100 for c in chunks)
    assert " ".join(chunks).split() == text.split()


@needs_ffmpeg
def test_fallback_to_next_engine_on_failure(studio, settings, monkeypatch):
    from reels_voice_studio.engines.mock_engine import MockEngine

    class Broken(MockEngine):
        name = "broken"
        def synthesize(self, *a, **k):
            raise EngineError("simulated outage")

    import reels_voice_studio.studio as st
    monkeypatch.setattr(st, "engine_chain", lambda *a, **k: [Broken(settings), MockEngine(settings)])
    path, info = studio.render_line("Hello there", "narrator")
    assert info["engine"] == "mock"
    assert "simulated outage" in info["fallback_from"][0]


@needs_ffmpeg
def test_speak_applies_speed_pitch_and_normalizes(studio):
    slow = studio.speak("one two three four five", "narrator", overrides={"speed": 0.8}, out="slow.wav", normalize=False)
    fast = studio.speak("one two three four five", "narrator", overrides={"speed": 1.6}, out="fast.wav", normalize=False)
    assert fast["duration"] < slow["duration"]
    res = studio.speak("loud and clear words here", "energetic_coach", out="hook.mp3")
    assert res["path"].endswith("hook.mp3") and res["engine"] == "mock"
    assert abs(audio.measure_loudness(res["path"])["integrated_lufs"] - (-14)) < 1.5


@needs_ffmpeg
def test_render_script_beats_and_captions(studio):
    script = "@cast A = narrator\n[A]: first line here\n[beat]\n[A]: second line\n[beat 8]\n[A]: third"
    res = studio.render_script(script, bpm=120, out="beats.wav")
    starts = [ln["start"] for ln in res["lines"]]
    assert starts[0] == 0.0
    assert (starts[1] * 2) == pytest.approx(round(starts[1] * 2))   # on a 0.5s grid
    assert starts[2] == pytest.approx(3.5)                          # beat #8 at 120 BPM
    assert res["captions"].endswith(".srt")
    cues = reels.parse_srt(open(res["captions"]).read())
    assert cues and cues[0].start == 0.0


@needs_ffmpeg
def test_render_script_cue_alignment_and_fit(studio):
    srt = "1\n00:00:01,000 --> 00:00:01,500\nthis line is much too long for its cue\n\n2\n00:00:03,000 --> 00:00:06,000\nok"
    res = studio.dub_srt(srt, voice="narrator", out="dub.wav", captions=False, max_speedup=1.3)
    a, b = res["lines"]
    assert a["start"] == pytest.approx(1.0) and a["sped_up"] == pytest.approx(1.3)
    assert b["start"] == pytest.approx(3.0)
    assert any("past its cue" in w for w in res["warnings"])


@needs_ffmpeg
def test_music_ducking_and_video(studio, tmp_path):
    music = tmp_path / "music.wav"
    audio.run_ffmpeg(["-f", "lavfi", "-i", "sine=f=220:d=8", str(music)])
    video = tmp_path / "clip.mp4"
    audio.run_ffmpeg(["-f", "lavfi", "-i", "testsrc2=s=180x320:d=5:r=15", "-f", "lavfi", "-i", "sine=f=440:d=5",
                      "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video)])
    res = studio.render_script("[A]: hello world this is a test", music=str(music), out="mix.wav", captions=False)
    assert res["path"].endswith("mix.wav")
    data, _ = audio.read_wav(res["path"])
    assert np.abs(data).max() > 0.05
    for mode in ("duck", "mix", "replace"):
        r = studio.render_script("[A]: on video", video=str(video), video_mode=mode, out=f"v_{mode}", captions=False)
        assert r["path"].endswith(".mp4") and r["duration"] == pytest.approx(5.0, abs=0.1)
        assert audio.has_audio_stream(r["path"])


@needs_ffmpeg
def test_narrate_markdown(studio, tmp_path):
    doc = tmp_path / "doc.md"
    doc.write_text("# Hello\n\nA paragraph.\n\n- a bullet\n")
    res = studio.narrate_document(str(doc))
    assert res["paragraphs"] == 3 and res["path"].endswith("doc.mp3")


@needs_ffmpeg
def test_audition_and_library(studio, tmp_path):
    res = audition(studio, "Same line", ["narrator", "villain", "nope_voice"], out_dir=tmp_path / "aud", fmt="wav")
    assert len([t for t in res["takes"] if "file" in t]) == 2
    assert "error" in res["takes"][2]
    assert res["combined"].endswith(".wav")
    studio.library.save("my_villain", "villain+whisper", {"pitch": -4, "fx": ["cave"]}, description="mine")
    spec = studio.resolve("my_villain+angry")
    assert spec.pitch == -4 and "cave" in spec.effects
    with pytest.raises(ValueError, match="built-in"):
        studio.library.save("narrator")
    assert studio.library.delete("my_villain")


def test_clone_requires_consent(studio):
    with pytest.raises(PermissionError, match="consent"):
        clone_voice(studio, "x", ["a.wav"])
    with pytest.raises(PermissionError):
        clone_voice(studio, "x", ["a.wav"], consent=True, consent_statement="ok")


def test_beat_grid():
    assert reels.beat_grid(120, 0.1, 2.0) == [0.1, 0.6, 1.1, 1.6]
    assert reels.beat_grid(120, 0, 4, every=4) == [0.0, 2.0, 4.0]


@needs_ffmpeg
def test_detect_beats(tmp_path):
    m = tmp_path / "kick.wav"
    audio.run_ffmpeg(["-f", "lavfi", "-i", "aevalsrc='0.8*sin(2*PI*60*t)*exp(-30*mod(t-0.2,0.6))*gte(t,0.2)':s=22050:d=20", str(m)])
    info = reels.detect_beats(m)
    assert info["bpm"] == pytest.approx(100, abs=2)
    assert min(abs(info["offset"] - 0.2), abs(info["offset"] - 0.8)) < 0.05


def test_caption_chunking():
    cues = reels.chunk_caption("This is a fairly long line of narration for captions.", 0, 4, max_words=4)
    assert len(cues) >= 3 and cues[0].start == 0 and cues[-1].end == pytest.approx(4)
    assert all(len(c.text.split()) <= 4 for c in cues)
