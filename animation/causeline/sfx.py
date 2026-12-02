"""Procedural sound design (numpy only): impacts, whooshes, hisses, heartbeats, crackles, beeps,
risers and a low suspense bed. Everything is synthesized, so there is nothing to license."""
from __future__ import annotations

import numpy as np

SR = 44100


def _t(d):
    return np.arange(int(d * SR)) / SR


def _env(n, a=0.005, r=0.2, curve=4.0):
    t = np.arange(n) / SR
    att = np.clip(t / max(a, 1e-4), 0, 1)
    dec = np.exp(-np.maximum(t - a, 0) * curve / max(r, 1e-4))
    return att * dec


def _lowpass(x, cutoff):
    """One-pole low-pass; cutoff may be an array (per sample)."""
    c = np.broadcast_to(np.asarray(cutoff, dtype=float), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def _highpass(x, cutoff):
    return x - _lowpass(x, cutoff)


def noise(d, seed=0):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def thud(d=0.6):
    t = _t(d)
    f = 70 * np.exp(-t * 6) + 38
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, d, 5)
    x += 0.3 * _lowpass(noise(d, 1), 300) * _env(len(t), 0.001, 0.08, 6)
    return x * 0.9


def inhale(d=0.5):
    n = noise(d, 2)
    t = _t(d)
    x = _highpass(_lowpass(n, 2500 + 2000 * t / d), 600)
    return x * np.sin(np.pi * t / d) ** 2 * 0.25


def whoosh(d=0.9, up=True, seed=3):
    t = _t(d)
    sweep = (300 + 4000 * (t / d) ** 1.5) if up else (4300 - 4000 * (t / d) ** 0.7)
    x = _lowpass(noise(d, seed), sweep)
    return x * np.sin(np.pi * t / d) ** 1.5 * 0.9


def hiss(d=4.0, seed=4):
    t = _t(d)
    x = _highpass(_lowpass(noise(d, seed), 3000 + 5000 * t / d), 900)
    return x * (t / d) ** 1.3 * 0.35


def heartbeat(d=4.0, bpm=80, accel=0.0):
    out = np.zeros(int(d * SR))
    t, k = 0.0, 0
    while t < d - 0.4:
        for off, amp in ((0.0, 1.0), (0.22, 0.7)):
            s = int((t + off) * SR)
            b = thud(0.25) * amp * 0.8
            out[s:s + len(b)] += b[: max(0, len(out) - s)]
        rate = bpm * (1 + accel * t / d)
        t += 60 / rate
        k += 1
    return out


def tear_pop(d=0.35):
    n = noise(d, 5)
    t = _t(d)
    x = _lowpass(n, 1800) * _env(len(t), 0.001, 0.12, 5) * 1.2
    x += np.sin(2 * np.pi * 180 * t) * _env(len(t), 0.001, 0.06, 6) * 0.8
    return x


def bubbles(d=3.0, seed=6):
    rng = np.random.default_rng(seed)
    out = 0.15 * _lowpass(noise(d, seed), 1200) * np.linspace(0.3, 1, int(d * SR))
    for _ in range(int(d * 14)):
        s = int(rng.uniform(0, d - 0.1) * SR)
        f = rng.uniform(500, 1600)
        tt = _t(0.06)
        blip = np.sin(2 * np.pi * f * (1 + 3 * tt) * tt) * _env(len(tt), 0.001, 0.05, 5) * rng.uniform(0.15, 0.4)
        out[s:s + len(blip)] += blip
    return out


def crackle(d=1.2, seed=7):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(d * SR))
    for _ in range(int(d * 60)):
        s = int(rng.uniform(0, d - 0.01) * SR)
        c = _highpass(noise(0.004, int(rng.integers(1e6))), 2000) * rng.uniform(0.2, 0.9)
        out[s:s + len(c)] += c[: len(out) - s]
    return out


def beeps(d=3.5, every=0.75, f=1046.0):
    out = np.zeros(int(d * SR))
    t = 0.1
    while t < d - 0.2:
        tt = _t(0.12)
        b = np.sin(2 * np.pi * f * tt) * _env(len(tt), 0.003, 0.12, 3) * 0.35
        s = int(t * SR)
        out[s:s + len(b)] += b
        t += every
    return out


def ring(d=3.0, f=3800):
    t = _t(d)
    return np.sin(2 * np.pi * f * t) * (0.25 + 0.75 * t / d) * np.sin(np.pi * np.minimum(t / d, 0.999)) ** 0.3 * 0.12


def riser(d=3.0):
    t = _t(d)
    f = 120 * 2 ** (3 * t / d)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + _lowpass(noise(d, 8), 400 + 5000 * t / d) * 0.4
    return x * (t / d) ** 2


def sting(d=1.2):
    t = _t(d)
    x = sum(np.sin(2 * np.pi * f * t) for f in (110, 116.5, 164.8)) / 3
    return x * _env(len(t), 0.01, d, 3) * 0.6


def suspense_bed(d, seed=9):
    """Low detuned drone with a slow pulse and a faint high shimmer."""
    t = _t(d)
    x = np.zeros_like(t)
    for f, a in ((55, 0.5), (55.4, 0.4), (82.4, 0.25), (110.3, 0.12)):
        ph = np.random.default_rng(seed).uniform(0, 6.28)
        x += a * np.sign(np.sin(2 * np.pi * f * t + ph)) * 0.5 + a * np.sin(2 * np.pi * f * t + ph)
    x = _lowpass(x, 500)
    pulse = 0.75 + 0.25 * np.sin(2 * np.pi * (100 / 60) * t) ** 8
    shimmer = _highpass(_lowpass(noise(d, seed + 1), 7000), 4000) * 0.02
    return (x * pulse * 0.25 + shimmer)


def mix_to(dst, clip, at_s, gain_db=0.0):
    s = int(at_s * SR)
    if s >= len(dst) or s < 0:
        return
    c = clip[: len(dst) - s] * 10 ** (gain_db / 20)
    dst[s:s + len(c)] += c
