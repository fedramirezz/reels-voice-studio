"""Render an episode's shots with Blender (bpy), one PNG sequence per shot.

    python render.py pilot1_sneeze                 # all shots, demo quality
    python render.py pilot1_sneeze --shots 1,12    # some shots
    python render.py pilot1_sneeze --still         # one mid-shot frame per shot (look check)
    python render.py pilot1_sneeze --res 1080 --samples 64   # final quality (use a GPU machine)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bpy  # noqa: E402

from causeline import studio  # noqa: E402

FPS = 24
LEAD = 0.08  # cut this many seconds before the line's first word


def load_episode(name):
    ep = HERE / "episodes" / name
    spec = importlib.util.spec_from_file_location(f"ep_{name}", ep / "shots.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    timing = json.loads((ep / "timing.json").read_text())
    return ep, mod, timing


def shot_table(mod, timing, fps=FPS, tail=0.35):
    words, firsts = timing["words"], mod.SHOT_FIRST_WORDS
    starts = [0.0] + [max(0.0, words[i]["start"] - LEAD) for i in firsts[1:]]
    ends = starts[1:] + [timing["duration"] + tail]
    # frame-exact boundaries on the global timeline
    fstarts = [round(t * fps) for t in starts]
    fends = [round(t * fps) for t in ends]
    table = []
    for k, (a, b) in enumerate(zip(fstarts, fends)):
        last = firsts[k + 1] if k + 1 < len(firsts) else len(words)
        table.append({"shot": k + 1, "start_frame": a, "frames": b - a, "start": a / fps,
                      "words": words[firsts[k]:last]})
    return table


def make_cue(entry, fps=FPS):
    def cue(text, occurrence=1):
        hits = [w for w in entry["words"] if w["word"].lower().strip(".,!?…").startswith(text.lower())]
        if len(hits) < occurrence:
            return None
        return max(1, round((hits[occurrence - 1]["start"] - entry["start"]) * fps) + 1)
    return cue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--shots", default="")
    ap.add_argument("--res", type=int, default=576, help="output width; height = 16/9 x width")
    ap.add_argument("--samples", type=int, default=12)
    ap.add_argument("--still", action="store_true")
    ap.add_argument("--frames", default="", help="comma list of frames to render (with one shot)")
    ap.add_argument("--debugcam", default="", help="x,y,z of a wide debug camera aimed at the scene centre")
    ap.add_argument("--out", default=str(HERE.parent / "renders"))
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    ep, mod, timing = load_episode(args.episode)
    table = shot_table(mod, timing)
    (ep / "shots.json").write_text(json.dumps([{k: v for k, v in t.items() if k != "words"} for t in table], indent=1))
    want = {int(s) for s in args.shots.split(",") if s} or {t["shot"] for t in table}
    for entry in table:
        if entry["shot"] not in want:
            continue
        n = entry["frames"]
        studio.new_scene(res=(args.res, round(args.res * 16 / 9)), samples=args.samples, fps=FPS)
        mod.SHOTS[entry["shot"] - 1](n, make_cue(entry))
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end = 1, n
        if args.debugcam:
            from mathutils import Vector
            x, y, z, ax, ay, az = [float(v) for v in args.debugcam.split(",")]
            studio.camera(Vector((x, y, z)), Vector((ax, ay, az)), lens=35, fstop=None, name="DebugCam")
        outdir = Path(args.out) / args.episode / f"shot{entry['shot']:02d}"
        outdir.mkdir(parents=True, exist_ok=True)
        if args.still or args.frames:
            frames = [int(f) for f in args.frames.split(",")] if args.frames else [max(1, n * 2 // 3)]
            for f in frames:
                studio.still(str(outdir / f"still_{f:04d}.png"), f)
            continue
        t = time.time()
        sc.render.filepath = str(outdir / "f_")
        sc.render.use_overwrite = False  # resume where a previous run stopped
        sc.render.use_placeholder = True
        bpy.ops.render.render(animation=True)
        print(f"shot {entry['shot']:02d}: {n} frames in {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
