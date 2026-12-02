"""Assemble a rendered episode into a finished 1080x1920 short:
shots -> one video (upscaled), voiceover + synthesized SFX + suspense bed (ducked under the voice),
word-by-word captions with colour highlights, loudness-normalized to -14 LUFS.

    python compose.py pilot1_sneeze                # captioned + clean versions in renders/<episode>/
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from causeline import sfx as S  # noqa: E402

FPS = 24
W, H = 1080, 1920


def run(cmd):
    print("+", " ".join(str(c) for c in cmd[:12]), "..." if len(cmd) > 12 else "")
    subprocess.run([str(c) for c in cmd], check=True)


def load(name):
    ep = HERE / "episodes" / name
    spec = importlib.util.spec_from_file_location("edit", ep / "edit.py")
    edit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(edit)
    timing = json.loads((ep / "timing.json").read_text())
    shots = json.loads((ep / "shots.json").read_text())
    return ep, edit, timing, shots


def clean(w):
    return re.sub(r"[^\w\-]", "", w).lower()


def find_word(words, text, occ=1):
    hits = [w for w in words if clean(w["word"]) == clean(text)]
    return hits[occ - 1] if len(hits) >= occ else None


# ---------------------------------------------------------------- picture
def build_picture(renders: Path, shots, out: Path):
    lst = out.with_suffix(".txt")
    lines = []
    for s in shots:
        d = renders / f"shot{s['shot']:02d}"
        frames = sorted(d.glob("f_*.png"))
        if len(frames) < s["frames"]:
            raise SystemExit(f"shot {s['shot']}: {len(frames)}/{s['frames']} frames rendered")
        clip = out.parent / f"_shot{s['shot']:02d}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-framerate", FPS, "-i", d / "f_%04d.png", "-frames:v", s["frames"],
             "-vf", f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.6:5:5:0.0,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "medium", clip])
        lines.append(f"file '{clip.name}'")
    lst.write_text("\n".join(lines) + "\n")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])


# ---------------------------------------------------------------- sound
def read_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(S.SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(S.SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


SOUNDS = {
    "thud": lambda: S.thud(0.7), "thud_small": lambda: S.thud(0.35) * 0.6, "inhale": lambda: S.inhale(0.45),
    "sting": lambda: S.sting(1.4), "whoosh": lambda: S.whoosh(1.0), "whoosh_soft": lambda: S.whoosh(1.6, seed=11) * 0.5,
    "whoosh_down": lambda: S.whoosh(0.5, up=False), "hiss": lambda: S.hiss(5.0), "heartbeat": lambda: S.heartbeat(3.5, 78),
    "heartbeat_fast": lambda: S.heartbeat(4.5, 100, accel=0.5), "tear_pop": lambda: S.tear_pop(), "bubbles": lambda: S.bubbles(3.6),
    "crackle": lambda: S.crackle(1.3), "beeps": lambda: S.beeps(3.8), "ring": lambda: S.ring(4.5), "riser": lambda: S.riser(1.6),
}


def build_sound(ep, edit, timing, total_s, vo_path, out_wav):
    vo = read_audio(vo_path)
    n = int(total_s * S.SR)
    vo = np.pad(vo, (0, max(0, n - len(vo))))[:n]
    fx = np.zeros(n)
    words = timing["words"]
    for word, occ, name, gain, off in edit.SFX:
        w = find_word(words, word, occ)
        if w is None:
            print("! no word for sfx", word, occ)
            continue
        S.mix_to(fx, SOUNDS[name](), w["start"] + off, gain)
    bed = S.suspense_bed(total_s)[:n]
    bed = np.pad(bed, (0, n - len(bed)))
    # duck the bed under the voice (envelope follower), and cut it after the tear
    env = np.abs(vo)
    k = int(0.15 * S.SR)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    duck = 1.0 - 0.55 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
    for word, occ, dur in edit.DUCK_MUSIC_AT:
        w = find_word(words, word, occ)
        if w:
            a, b = int((w["start"] + 0.2) * S.SR), int((w["start"] + 0.2 + dur) * S.SR)
            duck[a:b] *= np.linspace(0.05, 1.0, b - a) ** 3
    # final 0.5 s before "let it out" goes silent except the voice (blueprint: silence then dry line)
    w = find_word(words, "let")
    if w:
        a, b = int((w["start"] - 0.6) * S.SR), int((w["start"] + 0.9) * S.SR)
        fx[a:b] *= 0.15
        duck[a:b] *= 0.1
    mix = vo * 1.0 + fx * 0.5 + bed * duck * 0.35
    write_wav(out_wav, mix / max(1.0, np.abs(mix).max()))


# ---------------------------------------------------------------- captions
def ass_color(hexc):
    r, g, b = hexc[1:3], hexc[3:5], hexc[5:7]
    return f"&H00{b}{g}{r}".upper()


def ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def captions(edit, timing, line_firsts, out_ass, y=1180):
    words = timing["words"]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Anton,118,&H00F0F5F5,&H00F0F5F5,&H000F0B0B,&H96000000,0,0,0,0,100,100,1,0,1,7,4,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    bounds = list(line_firsts) + [len(words)]
    for li in range(len(line_firsts)):
        lw = words[bounds[li]:bounds[li + 1]]
        hl = set(edit.LINE_HIGHLIGHTS.get(li, []))
        colours = dict(edit.HIGHLIGHTS)
        # chunk into groups of up to 3 words, breaking at punctuation
        groups, cur = [], []
        for i, w in enumerate(lw):
            key = clean(w["word"])
            # start a new group before a highlighted phrase so it lands on screen as one unit
            if cur and key in hl and clean(cur[-1]["word"]) not in hl:
                groups.append(cur); cur = []
            cur.append(w)
            nxt = clean(lw[i + 1]["word"]) if i + 1 < len(lw) else ""
            if len(cur) == 3 and not (key in hl and nxt in hl) or re.search(r"[.,!?…]$", w["word"]) or (key in hl and nxt not in hl):
                groups.append(cur); cur = []
        if cur:
            groups.append(cur)
        for gi, g in enumerate(groups):
            g_end = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else g[-1]["end"] + 0.25
            for k, w in enumerate(g):
                start = w["start"]
                end = g[k + 1]["start"] if k + 1 < len(g) else g_end
                parts = []
                for j, ww in enumerate(g[: k + 1]):
                    txt = ww["word"].strip(",.;:").replace("...", "").replace("…", "")
                    key = clean(ww["word"])
                    if key in hl:
                        c = ass_color(colours.get(key, "#FFD60A"))
                        pop = r"\fscx115\fscy115\t(0,170,\fscx100\fscy100)" if j == k else ""
                        parts.append(f"{{\\c{c}{pop}}}{txt.upper()}{{\\c&H00F0F5F5&\\fscx100\\fscy100}}")
                    else:
                        parts.append(txt)
                ev.append(f"Dialogue: 0,{ts(start)},{ts(end)},Cap,,0,0,0,,{{\\pos({W // 2},{y})}}" + " ".join(parts))
    out_ass.write_text(head + "\n".join(ev) + "\n")


def finish(episode, pic, out, vo=""):
    """Voice + SFX + bed + captions over a finished picture track -> <episode>_captioned.mp4 / _clean.mp4."""
    ep, edit, timing, shots = load(episode)
    vo = Path(vo) if vo else HERE / "assets" / episode.split("_")[0] / "vo.mp3"
    total_s = sum(s["frames"] for s in shots) / FPS
    wav = out / "_mix.wav"
    build_sound(ep, edit, timing, total_s, vo, wav)
    src = (ep / "shots.py").read_text()
    firsts = json.loads(re.search(r"SHOT_FIRST_WORDS = (\[.*?\])", src).group(1))
    ass = out / "captions.ass"
    captions(edit, timing, firsts, ass)
    fonts = HERE / ".cache" / "fonts"
    for tag, vf in (("captioned", f"ass={ass}:fontsdir={fonts}"), ("clean", "null")):
        final = out / f"{episode}_{tag}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-i", pic, "-i", wav, "-filter_complex",
             f"[0:v]{vf}[v];[1:a]acompressor=threshold=-20dB:ratio=3:attack=5:release=120,loudnorm=I=-14:TP=-1.0:LRA=9[a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", final])
        print("wrote", final)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--renders", default=str(HERE.parent / "renders"))
    ap.add_argument("--vo", default="")
    args = ap.parse_args()
    _, _, _, shots = load(args.episode)
    out = Path(args.renders) / args.episode
    pic = out / "_picture.mp4"
    build_picture(out, shots, pic)
    finish(args.episode, pic, out, args.vo)


if __name__ == "__main__":
    main()
