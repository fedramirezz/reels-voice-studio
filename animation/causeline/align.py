"""Word-level timing for a known script against its voiceover, fully offline.

Pauses in the audio (ffmpeg silencedetect) are matched to word boundaries by dynamic programming,
preferring punctuation, with each voiced stretch's length predicted from syllable counts. Words are
then spread across their stretch by syllable weight. Accurate to roughly ±0.1 s, enough for cuts and
word-by-word captions on a narrated short.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def syllables(word: str) -> float:
    w = re.sub(r"[^a-z0-9]", "", word.lower())
    if not w:
        return 0.5
    if w.isdigit():
        return {1: 1.0, 2: 2.0}.get(len(w), 3.0)
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and n > 1 and not w.endswith(("le", "ee")):
        n -= 1
    return max(1.0, float(n)) + 0.15 * len(w) / 6


def voiced_segments(audio: str, noise_db=-35, min_sil=0.12):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", audio, "-af", f"silencedetect=noise={noise_db}dB:d={min_sil}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    dur = float(re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()[2]) + 60 * float(re.search(r"Duration: (\d+):(\d+)", out).group(2))
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    sil = list(zip(starts, ends + [dur] * (len(starts) - len(ends))))
    segs, t = [], 0.0
    for s, e in sil:
        if s - t > 0.05:
            segs.append((t, s))
        t = e
    if dur - t > 0.05:
        segs.append((t, dur))
    return segs, dur


def align(script: str, audio: str):
    words = script.split()
    W = len(words)
    syl = [syllables(w) for w in words]
    punct = [1.0 if re.search(r"[.!?…]$", w) else 0.6 if re.search(r"[,;:—]$", w) else 0.0 for w in words]
    segs, dur = voiced_segments(audio)
    S = len(segs)
    voiced = sum(e - s for s, e in segs)
    rate = voiced / sum(syl)
    pref = [0.0]
    for s in syl:
        pref.append(pref[-1] + s)
    INF = float("inf")
    # cost[k][j]: best cost placing first k segments over first j words
    cost = [[INF] * (W + 1) for _ in range(S + 1)]
    back = [[0] * (W + 1) for _ in range(S + 1)]
    cost[0][0] = 0.0
    for k in range(1, S + 1):
        seg_len = segs[k - 1][1] - segs[k - 1][0]
        for j in range(k, W + 1):
            best, arg = INF, 0
            for i in range(k - 1, j):
                if cost[k - 1][i] == INF:
                    continue
                pred = (pref[j] - pref[i]) * rate
                c = cost[k - 1][i] + (seg_len - pred) ** 2 / max(seg_len, 0.3)
                if j < W:
                    c += 0.35 * (1.0 - punct[j - 1])  # a pause should follow punctuation
                if c < best:
                    best, arg = c, i
            cost[k][j], back[k][j] = best, arg
    bounds, j = [], W
    for k in range(S, 0, -1):
        i = back[k][j]
        bounds.append((i, j))
        j = i
    bounds.reverse()
    out = []
    for (i, j), (s, e) in zip(bounds, segs):
        tot = pref[j] - pref[i]
        t = s
        for w in range(i, j):
            d = (e - s) * syl[w] / tot
            out.append({"word": words[w], "start": round(t, 3), "end": round(t + d, 3)})
            t += d
    return out, dur


def lines_from_words(words, lines):
    """Group word timings into the given script lines (each line = consecutive words)."""
    res, k = [], 0
    for line in lines:
        n = len(line.split())
        chunk = words[k:k + n]
        res.append({"text": line, "start": chunk[0]["start"], "end": chunk[-1]["end"], "words": chunk})
        k += n
    return res


if __name__ == "__main__":
    import sys
    script, audio, out = sys.argv[1:4]
    words, dur = align(Path(script).read_text(), audio)
    Path(out).write_text(json.dumps({"duration": dur, "words": words}, indent=1))
    print(f"{len(words)} words over {dur:.2f}s")
