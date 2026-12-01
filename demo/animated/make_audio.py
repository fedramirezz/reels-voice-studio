#!/usr/bin/env python3
"""Voice + music for the animated demo, using reels-voice-studio itself.

Writes public/voice.wav, public/mix.wav (voice + ducked music, -14 LUFS) and src/timeline.json
(per-line start/end, speaker, and estimated word timings for one-word captions).

    python make_audio.py [--engine local|elevenlabs|openai]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
from pathlib import Path

import numpy as np

from reels_voice_studio import audio, reels
from reels_voice_studio.studio import Studio

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FPS = 30
TAIL = 0.9  # seconds after the last word


def word_times(text: str, start: float, end: float) -> list[dict]:
    """Spread a line's duration over its words by syllable-ish weight (letters + a bit per word)."""
    words = text.split()
    w = [len(re.sub(r"[^A-Za-z0-9]", "", x)) + 2.5 + (2.0 if x[-1:] in ".,!?" else 0.0) for x in words]
    total, t, out = sum(w), start, []
    for word, k in zip(words, w):
        d = (end - start) * k / total
        out.append({"w": word, "s": round(t, 3), "e": round(t + d, 3)})
        t += d
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default=None)
    args = ap.parse_args()
    (HERE / "public").mkdir(exist_ok=True)
    studio = Studio(engine=args.engine)
    script = (ROOT / "examples" / "demo_cartoon.txt").read_text()
    res = studio.render_script(script, out=str(HERE / "public" / "voice.wav"), captions=False, normalize=False, fmt="wav")
    lines = [{**{k: ln[k] for k in ("start", "end", "speaker", "voice", "text")},
              "words": word_times(ln["text"], ln["start"], ln["end"])} for ln in res["lines"]]
    duration = lines[-1]["end"] + TAIL
    frames = int(round(duration * FPS))

    # music: the same original 120 BPM bed generator as the flat demo (scripts/make_demo.py)
    spec = importlib.util.spec_from_file_location("make_demo", ROOT / "scripts" / "make_demo.py")
    md = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(md)  # type: ignore[union-attr]
    music = md.make_music(HERE / "public" / "music.wav", duration + 2)
    # style bible: music bed only ~5-10 dB under the voice, heavy compression, -14 LUFS
    mix = reels.mix(HERE / "public" / "voice.wav", HERE / "public" / "mix.wav", music=music, music_db=-13,
                    duck_music_db=7, duration=frames / FPS, target_lufs=-14.0)
    data, rate = audio.read_wav(HERE / "public" / "voice.wav")
    hop = rate / FPS
    env = [float(np.sqrt(np.mean(data[int(i * hop):int((i + 1) * hop)] ** 2))) if int(i * hop) < len(data) else 0.0
           for i in range(frames)]
    peak = max(env) or 1.0
    env = [round(min(1.0, e / (0.6 * peak)), 2) for e in env]
    (HERE / "src" / "timeline.json").write_text(json.dumps(
        {"fps": FPS, "frames": frames, "duration": round(frames / FPS, 3), "lines": lines, "env": env}))
    print(f"{len(lines)} lines, {duration:.2f}s ({frames} frames), mix {mix['loudness']['integrated_lufs']} LUFS,"
          f" engines {res['engines_used']}, cast {res['cast']}")
    for ln in lines:
        print(f"  {ln['start']:6.2f}-{ln['end']:6.2f} {ln['speaker']:<8} {ln['text']}")
    wps = sum(len(ln["text"].split()) for ln in lines) / duration
    print(f"pace {wps:.2f} words/s; voice file {audio.duration(HERE / 'public' / 'voice.wav'):.2f}s")


if __name__ == "__main__":
    main()
