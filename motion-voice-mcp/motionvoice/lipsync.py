"""Audio -> mouth shapes (visemes) for 2D lip-sync, language independent (works for Bangla, English, ...).

Shapes (Rhubarb-compatible letters in brackets):
  rest [X]   silence
  closed [A] M B P
  small [B]  K S T, most consonants, slightly open
  open [C]   E, short vowels
  wide [D]   A (big open)
  round [E]  O
  pucker [F] U W
  teeth [G]  F V
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

from .util import need_ffmpeg, out_path

SHAPES = ["rest", "closed", "small", "open", "wide", "round", "pucker", "teeth"]
RHUBARB = {"rest": "X", "closed": "A", "small": "B", "open": "C", "wide": "D", "round": "E", "pucker": "F", "teeth": "G"}
OPENNESS = {"rest": 0.0, "closed": 0.05, "small": 0.3, "open": 0.6, "wide": 1.0, "round": 0.7, "pucker": 0.35, "teeth": 0.2}


def load_pcm(path: str | Path, sr: int = 16000) -> tuple[np.ndarray, int]:
    r = subprocess.run([need_ffmpeg(), "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("could not decode audio: " + r.stderr.decode()[-500:])
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0, sr


def analyze(audio: str | Path, fps: int = 24, sensitivity: float = 1.0, min_hold_frames: int = 2) -> dict:
    pcm, sr = load_pcm(audio)
    hop = sr / fps
    n = max(1, int(len(pcm) / hop))
    win = int(hop * 2)
    rms, cent, zcr = np.zeros(n), np.zeros(n), np.zeros(n)
    freqs = np.fft.rfftfreq(win, 1 / sr)
    hann = np.hanning(win)
    for i in range(n):
        a = int(i * hop)
        seg = pcm[a:a + win]
        if len(seg) < win:
            seg = np.pad(seg, (0, win - len(seg)))
        rms[i] = np.sqrt(np.mean(seg ** 2))
        spec = np.abs(np.fft.rfft(seg * hann))
        band = (freqs > 80) & (freqs < 6000)
        s = spec[band]
        cent[i] = float((freqs[band] * s).sum() / (s.sum() + 1e-9))
        zcr[i] = np.mean(np.abs(np.diff(np.sign(seg)))) / 2

    voiced = rms[rms > 1e-4]
    ref = np.percentile(voiced, 90) if len(voiced) else 1.0
    level = np.clip(rms / (ref + 1e-9) * sensitivity, 0, 1.2)
    level = np.convolve(level, [0.25, 0.5, 0.25], mode="same")
    floor = 0.08

    shapes = []
    for i in range(n):
        lv, c, z = level[i], cent[i], zcr[i]
        if lv < floor:
            sh = "rest"
        elif lv < 0.22:
            sh = "teeth" if (z > 0.25 and c > 2500) else "closed" if lv < 0.14 else "small"
        elif z > 0.3 and c > 3000:
            sh = "teeth"
        elif lv > 0.8:
            sh = "round" if c < 900 else "wide" if c < 2200 else "open"
        elif lv > 0.45:
            sh = "pucker" if c < 750 else "round" if c < 1000 else "open"
        else:
            sh = "small"
        shapes.append(sh)

    # enforce minimum hold to avoid jitter
    if min_hold_frames > 1:
        i = 0
        while i < n:
            j = i
            while j < n and shapes[j] == shapes[i]:
                j += 1
            if j - i < min_hold_frames and i > 0:
                for k in range(i, j):
                    shapes[k] = shapes[i - 1]
            i = j

    frames = [{"frame": i, "t": round(i / fps, 3), "shape": s, "open": round(float(min(level[i], 1.0)) if s != "rest" else 0.0, 3)}
              for i, s in enumerate(shapes)]
    cues, start = [], 0
    for i in range(1, n + 1):
        if i == n or shapes[i] != shapes[start]:
            cues.append({"start": round(start / fps, 3), "end": round(i / fps, 3), "shape": shapes[start],
                         "value": RHUBARB[shapes[start]]})
            start = i
    return {"fps": fps, "duration": round(len(pcm) / sr, 3), "frames": frames, "mouthCues": cues}


def save(audio: str | Path, fps: int = 24, sensitivity: float = 1.0, output: str | None = None) -> dict:
    data = analyze(audio, fps, sensitivity)
    dst = out_path("lipsync", "json", output)
    dst.write_text(json.dumps({"metadata": {"soundFile": str(audio), "duration": data["duration"], "fps": fps},
                               "mouthCues": data["mouthCues"], "frames": data["frames"]}, indent=1), encoding="utf-8")
    counts: dict[str, int] = {}
    for f in data["frames"]:
        counts[f["shape"]] = counts.get(f["shape"], 0) + 1
    return {"json": str(dst), "duration": data["duration"], "fps": fps, "cue_count": len(data["mouthCues"]),
            "shape_counts": counts}
