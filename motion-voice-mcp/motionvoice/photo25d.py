"""Turn one still image into a 2.5D parallax clip (the "3D photo" effect).

Depth sources:
  auto       heuristic depth (lower part of frame + centre + sharp detail = nearer). No model needed.
  <path>     a greyscale depth map (white = near) e.g. from Depth Anything / Meta's tools / any AI.
  subject    a transparent PNG cut-out of the subject (same size as the image): subject near, rest far.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .motion import _noise, ease
from .util import need_ffmpeg, out_path

MOVES = ["dolly_in", "dolly_out", "orbit", "pan_left", "pan_right", "tilt_up", "tilt_down", "swing", "zoom_parallax",
         "float", "circle"]


def _auto_depth(img: Image.Image) -> np.ndarray:
    g = np.asarray(img.convert("L"), dtype=np.float32) / 255
    h, w = g.shape
    yy, xx = np.mgrid[0:h, 0:w]
    vertical = (yy / h) ** 1.2
    centre = 1 - np.clip(np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h * 0.55) / (h / 2)) ** 2), 0, 1)
    edges = np.asarray(img.convert("L").filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(max(w, h) / 60)),
                       dtype=np.float32)
    edges = edges / (edges.max() + 1e-6)
    sat = np.asarray(img.convert("HSV"), dtype=np.float32)[..., 1] / 255
    d = 0.45 * vertical + 0.25 * centre + 0.2 * edges + 0.1 * sat
    return (d - d.min()) / (d.max() - d.min() + 1e-6)


def load_depth(img: Image.Image, depth: str, invert: bool = False) -> np.ndarray:
    w, h = img.size
    if depth == "auto":
        d = _auto_depth(img)
    else:
        dm = Image.open(Path(depth).expanduser())
        if dm.mode == "RGBA" and np.asarray(dm)[..., 3].min() < 250:  # subject cut-out
            a = dm.getchannel("A").resize((w, h), Image.LANCZOS)
            d = np.asarray(a.filter(ImageFilter.MaxFilter(9)), dtype=np.float32) / 255
            d = 0.15 + 0.85 * d
        else:
            d = np.asarray(dm.convert("L").resize((w, h), Image.LANCZOS), dtype=np.float32) / 255
    if invert:
        d = 1 - d
    # smooth to reduce tearing at depth edges
    di = Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(w, h) / 200))
    return np.asarray(di, dtype=np.float32) / 255


def _camera(move: str, u: float, t: float, amount: float) -> tuple[float, float, float, float]:
    """Returns (shift_x, shift_y, zoom, dolly) where shifts are fractions of width."""
    a = amount
    e = ease("sine_in_out", u)
    s = math.sin(2 * math.pi * u)
    c = math.cos(2 * math.pi * u)
    return {
        "dolly_in": (0, 0, 1.0 + 0.04 * a * e, 0.10 * a * e),
        "dolly_out": (0, 0, 1.0 + 0.04 * a * (1 - e), 0.10 * a * (1 - e)),
        "zoom_parallax": (0, 0, 1.0 + 0.12 * a * e, -0.05 * a * e),
        "pan_left": (0.03 * a * (1 - 2 * e), 0, 1.04, 0),
        "pan_right": (-0.03 * a * (1 - 2 * e), 0, 1.04, 0),
        "tilt_up": (0, 0.025 * a * (1 - 2 * e), 1.04, 0),
        "tilt_down": (0, -0.025 * a * (1 - 2 * e), 1.04, 0),
        "orbit": (0.025 * a * s, 0.012 * a * (1 - c), 1.05, 0.02 * a * (1 - c) / 2),
        "circle": (0.025 * a * s, 0.02 * a * c, 1.05, 0),
        "swing": (0.03 * a * s, 0, 1.05, 0.03 * a * abs(s)),
        "float": (0.012 * a * _noise(t * 0.5, 3), 0.01 * a * _noise(t * 0.4, 8), 1.04, 0.015 * a * (1 + _noise(t * 0.3, 5)) / 2),
    }[move]


def _bilinear(src: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    h, w = src.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0 = x.astype(np.int32)
    y0 = y.astype(np.int32)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    a = src[y0, x0]
    b = src[y0, x0 + 1]
    c = src[y0 + 1, x0]
    d = src[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def photo_to_25d(image: str, depth: str = "auto", move: str = "dolly_in", duration: float = 5.0, fps: int = 30,
                 amount: float = 1.0, width: int = 1080, height: int = 1920, invert_depth: bool = False,
                 loop: bool = False, audio: str | None = None, output: str | None = None,
                 save_depth: bool = True) -> dict:
    if move not in MOVES:
        raise ValueError(f"move must be one of {', '.join(MOVES)}")
    src_img = Image.open(Path(image).expanduser()).convert("RGB")
    # cover-fit to output with 8% overscan so edges never show
    over = 1.08
    s = max(width * over / src_img.width, height * over / src_img.height)
    sw, sh = int(src_img.width * s), int(src_img.height * s)
    big = src_img.resize((sw, sh), Image.LANCZOS)
    depth_map = load_depth(big, depth, invert_depth)
    if save_depth:
        dp = out_path("depth", "png", None if not output else Path(output).stem + "-depth.png")
        Image.fromarray((depth_map * 255).astype(np.uint8)).save(dp)
    src = np.asarray(big, dtype=np.float32)
    ox, oy = (sw - width) / 2, (sh - height) / 2
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    cx, cy = width / 2, height / 2
    dst = out_path("photo25d", "mp4", output)
    cmd = [need_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{width}x{height}", "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", str(Path(audio).expanduser()), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", f"{duration:.3f}", str(dst)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = int(duration * fps)
    # depth sampled at destination (approx.) — iterate twice for better accuracy
    for i in range(n):
        t = i / fps
        u = (t / duration) if not loop else (t / duration)
        if loop and move in ("dolly_in", "dolly_out", "zoom_parallax", "pan_left", "pan_right", "tilt_up", "tilt_down"):
            u = 0.5 - 0.5 * math.cos(2 * math.pi * t / duration)
            u = u if u <= 1 else 1
        shx, shy, zoom, dolly = _camera(move, u, t, amount)
        px = xx + ox
        py = yy + oy
        for _ in range(2):
            dz = _bilinear(depth_map[..., None], px, py)[..., 0]
            k = zoom * (1 + dolly * dz * 2.2)
            px = (xx - cx) / k + cx + ox + shx * width * (dz - 0.5) * 2
            py = (yy - cy) / k + cy + oy + shy * width * (dz - 0.5) * 2
        frame = _bilinear(src, px, py)
        try:
            proc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
        except BrokenPipeError:
            break
    proc.stdin.close()
    err = proc.stderr.read().decode()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed: " + err[-1200:])
    res = {"video": str(dst), "duration": duration, "fps": fps, "width": width, "height": height, "move": move}
    if save_depth:
        res["depth_map"] = str(dp)
    return res
