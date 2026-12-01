#!/usr/bin/env python3
"""Build the demo Reel: the toolkit voices, times, mixes and captions its own promo video.

    pip install -e ".[local,demo]" && rvs download-local-model
    python scripts/make_demo.py                 # -> output/demo/reels-voice-studio-demo.mp4
    python scripts/make_demo.py --engine elevenlabs

Everything is generated here: an original 120 BPM music bed (numpy), the voiceover
(examples/demo_reel.txt), audio-reactive 1080x1920 visuals (Pillow), then music ducking,
-14 LUFS loudness and burned-in captions via reels_voice_studio.reels.mix_into_video.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from reels_voice_studio import audio, reels
from reels_voice_studio.studio import Studio

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1080, 1920, 30
BPM = 120
SR = 44100

# One scene per speaker turn, in script order.
SCENES = [
    dict(kicker="HOOK · hype_announcer", title="Voiced by\nClaude", colors=("#1b1035", "#5b21b6"), accent="#f0abfc"),
    dict(kicker="REELS PROFILE · deadpan_documentary", title="The creator,\nin the wild", colors=("#0c2a1f", "#166534"), accent="#86efac"),
    dict(kicker="STACKED · energetic_coach+excited", title="20 profiles\n44 moods", colors=("#3b0a0a", "#c2410c"), accent="#fdba74"),
    dict(kicker="CHARACTER · narrator+pirate", title="Arr.", colors=("#0b1d3a", "#1d4ed8"), accent="#93c5fd"),
    dict(kicker="EFFECT · robot", title="52 audio\neffects", colors=("#111827", "#374151"), accent="#5eead4"),
    dict(kicker="EFFECT · walkie_talkie", title="Music ducks\nunder speech", colors=("#1c1917", "#78350f"), accent="#fcd34d"),
    dict(kicker="BEAT SYNC · villain", title="Lands on\nthe beat", colors=("#2a0a1e", "#9d174d"), accent="#f9a8d4"),
    dict(kicker="ENGINES · warm_storyteller", title="Offline, or\nElevenLabs\n& OpenAI", colors=("#0f2830", "#0e7490"), accent="#a5f3fc"),
    dict(kicker="REELS VOICE STUDIO", title="Just ask\nClaude.", colors=("#1b1035", "#7c3aed"), accent="#f0abfc"),
]


# ── fonts ─────────────────────────────────────────────────────────────────────
def _font_path(name: str, fallbacks: tuple[str, ...]) -> str | None:
    if shutil.which("fc-match"):
        for n in (name, *fallbacks):
            out = subprocess.run(["fc-match", "-f", "%{file}", n], capture_output=True, text=True).stdout.strip()
            if out and Path(out).exists() and (n.split(":")[0].lower().replace(" ", "") in out.lower().replace("-", "").replace(" ", "")):
                return out
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            return p
    return None


def font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont:
    path = _font_path("JetBrains Mono:bold", ("DejaVu Sans Mono:bold",)) if mono else \
        _font_path("Inter:black", ("Inter Display:black", "Helvetica Neue:bold", "Arial:bold", "DejaVu Sans:bold"))
    return ImageFont.truetype(path, size) if path else ImageFont.load_default()


# ── music ─────────────────────────────────────────────────────────────────────
def make_music(path: Path, seconds: float) -> Path:
    """An original 4-on-the-floor bed: kick, hats, bass and a soft pad over Am–F–C–G."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    beat = 60 / BPM
    out = np.zeros((n, 2), dtype=np.float64)

    def add(sig: np.ndarray, start: float, gain=(1.0, 1.0)):
        i = int(start * SR)
        if i >= n:
            return
        k = min(len(sig), n - i)
        out[i:i + k, 0] += sig[:k] * gain[0]
        out[i:i + k, 1] += sig[:k] * gain[1]

    kt = np.arange(int(0.35 * SR)) / SR
    kick = np.sin(2 * np.pi * (45 * kt + 75 / 30 * (1 - np.exp(-30 * kt)))) * np.exp(-9 * kt)
    rng = np.random.default_rng(7)
    ht = np.arange(int(0.06 * SR)) / SR
    hat = np.diff(rng.standard_normal(len(ht) + 1)) * np.exp(-70 * ht) * 0.18
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G (MIDI)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731

    for b in range(int(seconds / beat) + 1):
        bt = b * beat
        add(kick * 0.9, bt)
        add(hat, bt + beat / 2, (0.7, 1.0))
        if b % 2:
            add(hat * 0.6, bt + beat * 0.75, (1.0, 0.7))
        root = chords[(b // 4) % 4][0] - 24
        for half in (0, 1):
            st = np.arange(int(beat / 2 * 0.9 * SR)) / SR
            f = hz(root)
            note = (np.sin(2 * np.pi * f * st) + 0.35 * np.sin(4 * np.pi * f * st)) * np.minimum(1, st / 0.005) * np.exp(-4 * st)
            add(note * 0.28, bt + half * beat / 2)
    bar = 4 * beat
    for c in range(int(seconds / bar) + 1):
        pt = np.arange(int(bar * SR)) / SR
        env = np.minimum(1, pt / 0.4) * np.minimum(1, (bar - pt) / 0.3)
        pad = sum(np.sin(2 * np.pi * hz(m) * pt + i) for i, m in enumerate(chords[c % 4])) * env * 0.05
        add(pad, c * bar, (1.0, 0.85))
        add(np.roll(pad, 400), c * bar, (0.85, 1.0))
    fade = np.minimum(1, (seconds - t) / 1.5)[:, None]
    out = out * fade
    out /= np.abs(out).max() / 0.8
    pcm = (out * 32767).astype("<i2")
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


# ── visuals ───────────────────────────────────────────────────────────────────
def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def scene_background(sc: dict) -> Image.Image:
    a, b = (np.array(hex_rgb(c), dtype=np.float32) for c in sc["colors"])
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(0, 1, W)[None, :, None]
    mix = np.clip(0.75 * y + 0.25 * x, 0, 1)
    img = Image.fromarray((a * (1 - mix) + b * mix).astype(np.uint8), "RGB")
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse((W * 0.35, H * 0.05, W * 1.35, H * 0.55), fill=hex_rgb(sc["accent"]))
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    return Image.blend(img, Image.fromarray(np.minimum(255, np.array(img, np.int16) + np.array(glow) // 3).astype(np.uint8)), 1.0)


def scene_text(sc: dict) -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    kf = font(34, mono=True)
    pad = 26
    tw = d.textlength(sc["kicker"], font=kf)
    d.rounded_rectangle((90, 300, 90 + tw + pad * 2, 300 + 74), radius=37, fill=(255, 255, 255, 34),
                        outline=hex_rgb(sc["accent"]) + (200,), width=3)
    d.text((90 + pad, 300 + 17), sc["kicker"], font=kf, fill=hex_rgb(sc["accent"]) + (255,))
    lines = sc["title"].split("\n")
    size = 150 if max(len(s) for s in lines) <= 11 else 124
    tf = font(size)
    y = 430
    for ln in lines:
        d.text((86, y), ln, font=tf, fill=(255, 255, 255, 255))
        y += int(size * 1.08)
    return layer


def footer(d: ImageDraw.ImageDraw) -> None:
    f = font(30, mono=True)
    txt = "reels-voice-studio  ·  made with Claude Code"
    d.text(((W - d.textlength(txt, font=f)) / 2, H - 150), txt, font=f, fill=(255, 255, 255, 150))


def voice_envelope(voice_wav: Path, frames: int) -> np.ndarray:
    data, rate = audio.read_wav(voice_wav)
    hop = rate / FPS
    env = np.zeros(frames)
    for i in range(frames):
        seg = data[int(i * hop):int((i + 1) * hop)]
        env[i] = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
    return env / (env.max() or 1.0)


def render_visuals(lines: list[dict], voice_wav: Path, duration: float, out: Path) -> Path:
    frames = int(duration * FPS)
    env = voice_envelope(voice_wav, frames)
    # scene boundaries: a new scene whenever the speaker changes
    starts, prev = [], None
    for ln in lines:
        if ln["speaker"] != prev:
            starts.append(ln["start"])
            prev = ln["speaker"]
    assert len(starts) == len(SCENES), f"{len(starts)} speaker turns vs {len(SCENES)} scenes"
    starts[0] = 0.0
    bgs = [scene_background(s) for s in SCENES]
    texts = [scene_text(s) for s in SCENES]
    rng = np.random.default_rng(3)
    bar_shape = 0.55 + 0.45 * np.sin(np.linspace(0, np.pi, 41)) * (0.7 + 0.3 * rng.random(41))
    hist = np.zeros(41)
    beat = 60 / BPM

    ff = subprocess.Popen([audio.ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                           "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(out)],
                          stdin=subprocess.PIPE)
    for f in range(frames):
        t = f / FPS
        si = max(i for i, s in enumerate(starts) if s <= t + 1e-6)
        sc = SCENES[si]
        accent = hex_rgb(sc["accent"])
        age = t - starts[si]
        frame = bgs[si].copy()
        if si > 0 and age < 0.2:  # quick crossfade from the previous scene
            frame = Image.blend(bgs[si - 1], frame, age / 0.2)
        # title: slide up + fade in
        k = min(1.0, age / 0.3)
        ease = 1 - (1 - k) ** 3
        txt = texts[si]
        if ease < 1:
            alpha = txt.getchannel("A").point(lambda v, e=ease: int(v * e))
            txt = txt.copy()
            txt.putalpha(alpha)
        frame.paste(txt, (0, int(60 * (1 - ease))), txt)
        d = ImageDraw.Draw(frame, "RGBA")
        # progress bar
        d.rectangle((0, 0, W, 10), fill=(255, 255, 255, 40))
        d.rectangle((0, 0, int(W * t / duration), 10), fill=accent + (255,))
        # beat dots (4 per bar) – the active one pulses on the beat
        pos = t / beat
        cur = int(pos) % 4
        pulse = max(0.0, 1 - (pos - int(pos)) * 3)
        for i in range(4):
            cx, cy = 90 + i * 44, 220
            r = 11 + (6 * pulse if i == cur else 0)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent + ((255 if i == cur else 70),))
        # audio-reactive waveform
        level = env[f]
        hist = np.roll(hist, 1)
        hist[0] = level
        cy, bw, gap = 1160, 16, 8
        total = len(bar_shape) * (bw + gap) - gap
        x0 = (W - total) / 2
        for i, s in enumerate(bar_shape):
            lv = hist[min(len(hist) - 1, abs(i - 20) // 2)]
            h = 10 + 170 * s * lv
            x = x0 + i * (bw + gap)
            d.rounded_rectangle((x, cy - h, x + bw, cy + h), radius=bw // 2, fill=accent + (int(120 + 135 * lv),))
        footer(d)
        ff.stdin.write(frame.tobytes())  # type: ignore[union-attr]
    ff.stdin.close()  # type: ignore[union-attr]
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding frames")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", default=None, help="auto | elevenlabs | openai | local")
    ap.add_argument("--out", default="output/demo/reels-voice-studio-demo.mp4")
    args = ap.parse_args()
    work = Path("output/demo")
    work.mkdir(parents=True, exist_ok=True)
    studio = Studio(engine=args.engine)

    print("1/4 voicing the script …", flush=True)
    script = (ROOT / "examples" / "demo_reel.txt").read_text()
    res = studio.render_script(script, out=str(work / "voice.wav"), bpm=BPM, beat_every=2, captions=True,
                               caption_words=4, normalize=False, fmt="wav")
    for w in res.get("warnings", []):
        print("   warning:", w)
    duration = res["lines"][-1]["end"] + 1.6

    print("2/4 composing the music bed …", flush=True)
    music = make_music(work / "music.wav", duration + 2)

    print("3/4 rendering visuals …", flush=True)
    visuals = render_visuals(res["lines"], work / "voice.wav", duration, work / "visuals.mp4")

    print("4/4 mixing: ducking, loudness, captions …", flush=True)
    final = reels.mix_into_video(visuals, work / "voice.wav", args.out, mode="replace", music=music,
                                 music_db=-15, duck_music_db=11, captions_srt=res["captions"], burn_captions=True)
    print(f"done → {final['path']}  ({final['duration']}s, {final['loudness']['integrated_lufs']} LUFS)")
    print("engines:", res["engines_used"], " cast:", res["cast"])


if __name__ == "__main__":
    main()
