#!/usr/bin/env python3
"""Mux the rendered picture with the -14 LUFS mix, then QA every frame.

    python finish.py [out/video.mp4] [out/reels-voice-studio-cartoon.mp4]

Checks (per frame, from a 1/4-size decode): black or white frames, frozen spans (>= 12 identical frames, the style
reference never holds still), single-frame pops (a frame unlike both neighbours outside the planned cuts), plus
loudness and duration. Writes a contact sheet next to the output.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
W, H = 270, 480


def frames(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32) / 255


def main() -> None:
    video = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "out" / "video.mp4"
    final = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "out" / "reels-voice-studio-cartoon.mp4"
    tl = json.loads((HERE / "src" / "timeline.json").read_text())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(HERE / "public" / "mix.wav"), "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)], check=True)

    fr = frames(final)
    n = len(fr)
    mean = fr.reshape(n, -1).mean(1)
    diff = np.abs(np.diff(fr, axis=0)).reshape(n - 1, -1).mean(1)
    issues = []
    for i, m in enumerate(mean):
        if m < 0.04: issues.append(f"frame {i}: near-black ({m:.3f})")
        if m > 0.96: issues.append(f"frame {i}: near-white ({m:.3f})")
    run = 0
    for i, d in enumerate(diff):
        run = run + 1 if d < 0.0008 else 0
        if run == 12: issues.append(f"frames {i - 11}-{i + 1}: frozen for 12+ frames")
    cuts = {round(ln["start"] * tl["fps"]) for ln in tl["lines"]}
    for i in range(1, n - 1):
        if diff[i - 1] > 0.12 and diff[i] > 0.12 and not any(abs(i - c) <= 4 for c in cuts):
            issues.append(f"frame {i}: single-frame pop (unlike both neighbours)")
    lufs = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    li = json.loads(lufs[lufs.rindex("{"):lufs.rindex("}") + 1])
    print(f"{final}: {n} frames ({n / tl['fps']:.2f}s, timeline {tl['frames']}), luma mean {mean.mean():.2f} "
          f"(min {mean.min():.2f}, max {mean.max():.2f}), loudness {li['input_i']} LUFS / TP {li['input_tp']} dB")
    print("QA:", "no issues" if not issues else f"{len(issues)} issue(s)")
    for x in issues[:40]:
        print("  -", x)
    sheet = final.with_suffix(".sheet.jpg")
    picks = np.linspace(0, n - 1, 12).astype(int)
    sel = "+".join(f"eq(n\\,{p})" for p in picks)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(final), "-vf", f"select='{sel}',scale={W}:{H},tile=6x2", "-frames:v", "1",
                    "-vsync", "vfr", str(sheet)], check=True)
    print("sheet:", sheet)


if __name__ == "__main__":
    main()
