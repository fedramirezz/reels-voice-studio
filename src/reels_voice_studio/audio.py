"""Thin ffmpeg helpers shared by effects, rendering and Reels mixing."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

WORK_RATE = 44100  # internal sample rate for every intermediate WAV


class FFmpegError(RuntimeError):
    pass


def ffmpeg_bin() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise FFmpegError("ffmpeg is not installed or not on PATH (macOS: `brew install ffmpeg`, Ubuntu: `apt install ffmpeg`).")
    return exe


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def run_ffmpeg(args: list[str]) -> None:
    cmd = [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise FFmpegError(f"ffmpeg failed: {' '.join(cmd)}\n{proc.stderr.strip()}")


def duration(path: str | Path) -> float:
    exe = shutil.which("ffprobe")
    if not exe:
        raise FFmpegError("ffprobe is not installed (it ships with ffmpeg).")
    proc = subprocess.run(
        [exe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise FFmpegError(proc.stderr.strip())
    return float(json.loads(proc.stdout)["format"]["duration"])


def has_audio_stream(path: str | Path) -> bool:
    exe = shutil.which("ffprobe") or "ffprobe"
    proc = subprocess.run(
        [exe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return bool(proc.stdout.strip())


def tmp_wav(prefix: str = "rvs_") -> Path:
    fd = tempfile.NamedTemporaryFile(prefix=prefix, suffix=".wav", delete=False)
    fd.close()
    return Path(fd.name)


def write_wav(path: str | Path, samples: np.ndarray, rate: int) -> Path:
    """Write float32 [-1, 1] mono samples to 16-bit PCM WAV (no ffmpeg needed)."""
    data = np.clip(np.asarray(samples, dtype=np.float32).reshape(-1), -1.0, 1.0)
    pcm = (data * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes(pcm.tobytes())
    return Path(path)


def read_pcm_mono(path: str | Path, rate: int = 22050) -> np.ndarray:
    """Decode any audio/video file to a mono float32 array via ffmpeg."""
    cmd = [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise FFmpegError(proc.stderr.decode(errors="ignore"))
    return np.frombuffer(proc.stdout, dtype="<f4").copy()


def to_work_wav(src: str | Path, dst: str | Path | None = None) -> Path:
    """Convert any input to the internal mono WAV format."""
    dst = Path(dst) if dst else tmp_wav()
    run_ffmpeg(["-i", str(src), "-ac", "1", "-ar", str(WORK_RATE), "-c:a", "pcm_s16le", str(dst)])
    return dst


def silence(seconds: float, dst: str | Path | None = None) -> Path:
    dst = Path(dst) if dst else tmp_wav("rvs_sil_")
    n = max(1, int(round(max(0.0, seconds) * WORK_RATE)))
    return write_wav(dst, np.zeros(n, dtype=np.float32), WORK_RATE)


def concat(paths: list[Path], dst: str | Path) -> Path:
    """Concatenate WAV clips (all in the internal format) into one WAV."""
    if not paths:
        raise ValueError("nothing to concatenate")
    args: list[str] = []
    for p in paths:
        args += ["-i", str(p)]
    graph = "".join(f"[{i}:a]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=0:a=1[out]"
    run_ffmpeg([*args, "-filter_complex", graph, "-map", "[out]", "-ac", "1", "-ar", str(WORK_RATE), str(dst)])
    return Path(dst)


def export(src: str | Path, dst: str | Path, bitrate: str = "192k") -> Path:
    """Write the final file; format follows the extension (.mp3, .wav, .m4a, .ogg, .flac)."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    ext = dst.suffix.lower()
    codec = {
        ".mp3": ["-c:a", "libmp3lame", "-b:a", bitrate],
        ".m4a": ["-c:a", "aac", "-b:a", bitrate],
        ".aac": ["-c:a", "aac", "-b:a", bitrate],
        ".ogg": ["-c:a", "libvorbis", "-q:a", "6"],
        ".flac": ["-c:a", "flac"],
        ".wav": ["-c:a", "pcm_s16le"],
    }.get(ext)
    if codec is None:
        raise ValueError(f"unsupported output format: {ext}")
    run_ffmpeg(["-i", str(src), *codec, str(dst)])
    return dst


_LOUDNORM_JSON = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def measure_loudness(path: str | Path) -> dict:
    """Integrated loudness (LUFS), true peak and LRA via ffmpeg's loudnorm analyzer."""
    cmd = [ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(path),
           "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    match = _LOUDNORM_JSON.search(proc.stderr)
    if not match:
        raise FFmpegError(f"could not measure loudness: {proc.stderr[-500:]}")
    data = json.loads(match.group(0))
    return {
        "integrated_lufs": float(data["input_i"]),
        "true_peak_db": float(data["input_tp"]),
        "lra": float(data["input_lra"]),
        "threshold": float(data["input_thresh"]),
    }


def loudnorm(src: str | Path, dst: str | Path, target_lufs: float = -14.0, true_peak: float = -1.0,
             lra: float = 11.0, stereo: bool = False, rate: int = WORK_RATE) -> Path:
    """Two-pass EBU R128 loudness normalization (short-form platforms ≈ -14 LUFS)."""
    m = measure_loudness(src)
    if m["integrated_lufs"] == float("-inf") or m["integrated_lufs"] < -70:
        shutil.copyfile(src, dst)
        return Path(dst)
    filt = (
        f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:"
        f"measured_I={m['integrated_lufs']}:measured_TP={m['true_peak_db']}:"
        f"measured_LRA={m['lra']}:measured_thresh={m['threshold']}:linear=true"
    )
    run_ffmpeg(["-i", str(src), "-af", filt, "-ar", str(rate), "-ac", "2" if stereo else "1", str(dst)])
    # loudnorm can miss on short clips (gating / dynamic fallback): trim the residual with plain gain.
    try:
        got = measure_loudness(dst)["integrated_lufs"]
    except FFmpegError:
        return Path(dst)
    diff = target_lufs - got
    if abs(diff) > 0.3 and abs(diff) < 12:
        fixed = Path(dst).with_name(Path(dst).stem + "_gain" + Path(dst).suffix)
        run_ffmpeg(["-i", str(dst), "-af", f"volume={diff:.2f}dB,alimiter=limit={10 ** ((true_peak - 0.5) / 20):.3f}:level=disabled",
                    "-ar", str(rate), "-ac", "2" if stereo else "1", str(fixed)])
        fixed.replace(dst)
    return Path(dst)


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    """Read a 16-bit PCM WAV (mono or stereo -> mono) as float32."""
    with wave.open(str(path), "rb") as w:
        n, ch, rate, width = w.getnframes(), w.getnchannels(), w.getframerate(), w.getsampwidth()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError("expected 16-bit PCM WAV")
    data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, rate
