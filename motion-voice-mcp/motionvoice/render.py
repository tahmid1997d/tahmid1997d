"""2D / 2.5D scene renderer.

A scene is a JSON-able dict. Positions are fractions of the canvas (0..1), so the same scene works in
9:16, 1:1 or 16:9. Layers can be images, text, shapes, particles or empty groups (for rigs). Each layer
can combine looping motion presets, keyframes, a spline path, entrance/exit animations, a parent
(puppet rigs), a depth (2.5D parallax) and lip-sync + blinking for characters.

See README.md for the full scene reference.
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import os
import random
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import motion as M
from .lipsync import OPENNESS, analyze
from .util import find_font, need_ffmpeg, out_path, probe_duration, resolve_input, run_ffmpeg

# ---------------------------------------------------------------- matrices


def _T(x, y):
    return np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], dtype=float)


def _S(sx, sy):
    return np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=float)


def _R(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=float)


def _color(c, default=(255, 255, 255, 255)):
    if c is None:
        return default
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c) + ((255,) if len(c) == 3 else ())
    c = c.lstrip("#")
    if len(c) in (3, 4):
        c = "".join(ch * 2 for ch in c)
    vals = [int(c[i:i + 2], 16) for i in range(0, len(c), 2)]
    return tuple(vals + [255] * (4 - len(vals)))


# ---------------------------------------------------------------- assets
@lru_cache(maxsize=64)
def _load_image(path: str) -> Image.Image:
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"image not found: {path}")
    return Image.open(p).convert("RGBA")


@lru_cache(maxsize=32)
def _font(path: str | None, size: int) -> ImageFont.FreeTypeFont:
    fp = find_font(path)
    if not fp:
        return ImageFont.load_default(size)
    try:
        return ImageFont.truetype(fp, size, layout_engine=ImageFont.Layout.RAQM)
    except Exception:
        return ImageFont.truetype(fp, size)


def render_text(text: str, size: int = 80, color="#ffffff", font: str | None = None, stroke: int = 0,
                stroke_color="#000000", bg=None, padding: int = 0, align: str = "center",
                shadow: bool = False, max_width: int | None = None, line_spacing: float = 1.25) -> Image.Image:
    f = _font(font, int(size))
    lines: list[str] = []
    for para in str(text).split("\n"):
        if not max_width:
            lines.append(para)
            continue
        cur = ""
        for w in para.split(" "):
            test = (cur + " " + w).strip()
            if cur and f.getlength(test) > max_width:
                lines.append(cur)
                cur = w
            else:
                cur = test
        lines.append(cur)
    lh = int(size * line_spacing)
    widths = [int(f.getlength(ln)) for ln in lines] or [1]
    pad = padding + stroke + (int(size * 0.08) if shadow else 0) + int(size * 0.15)
    W = max(widths) + 2 * pad
    H = lh * len(lines) + 2 * pad
    im = Image.new("RGBA", (max(W, 2), max(H, 2)), _color(bg, (0, 0, 0, 0)) if bg else (0, 0, 0, 0))
    if bg:
        im = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 0, W - 1, H - 1], radius=int(size * 0.35), fill=_color(bg))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = pad if align == "left" else (W - widths[i]) // 2 if align == "center" else W - pad - widths[i]
        y = pad + i * lh
        if shadow:
            sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((x + size * 0.05, y + size * 0.06), ln, font=f, fill=(0, 0, 0, 150),
                                    stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
            im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(size * 0.05)))
            d = ImageDraw.Draw(im)
        d.text((x, y), ln, font=f, fill=_color(color), stroke_width=int(stroke), stroke_fill=_color(stroke_color))
    return im


def render_shape(spec: dict, W: int, H: int) -> Image.Image:
    kind = spec.get("shape", "rect")
    w = max(2, int(spec.get("w", 0.2) * W))
    h = max(2, int(spec.get("h", spec.get("w", 0.2) * W / H) * H))
    ss = 2
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fill = _color(spec.get("fill", "#ffffff"))
    outline = _color(spec["outline"]) if spec.get("outline") else None
    lw = int(spec.get("line_width", 0) * ss)
    box = [lw // 2, lw // 2, w * ss - 1 - lw // 2, h * ss - 1 - lw // 2]
    if kind == "rect":
        d.rounded_rectangle(box, radius=int(spec.get("radius", 0) * min(w, h) * ss), fill=fill, outline=outline, width=lw)
    elif kind in ("circle", "ellipse"):
        d.ellipse(box, fill=fill, outline=outline, width=lw)
    elif kind in ("star", "polygon", "triangle"):
        n = int(spec.get("points", 5 if kind == "star" else 3))
        cx, cy, R = w * ss / 2, h * ss / 2, min(w, h) * ss / 2 - lw
        pts = []
        for i in range(n * (2 if kind == "star" else 1)):
            rr = R if (kind != "star" or i % 2 == 0) else R * spec.get("inner", 0.45)
            a = -math.pi / 2 + i * math.pi / (n if kind == "star" else n / 2)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=fill, outline=outline, width=lw)
    elif kind == "line":
        d.line([0, h * ss / 2, w * ss, h * ss / 2], fill=fill, width=max(lw, h * ss))
    else:
        raise ValueError(f"unknown shape '{kind}'")
    if spec.get("gradient"):
        g = _gradient((w * ss, h * ss), spec["gradient"], spec.get("angle", 90))
        g.putalpha(im.getchannel("A"))
        im = g
    return im.resize((w, h), Image.LANCZOS)


def _gradient(size, colors, angle=90) -> Image.Image:
    w, h = size
    cols = np.array([_color(c) for c in colors], dtype=float)
    a = math.radians(angle)
    yy, xx = np.mgrid[0:h, 0:w]
    proj = (xx / max(w - 1, 1) - 0.5) * math.cos(a) + (yy / max(h - 1, 1) - 0.5) * math.sin(a)
    proj = (proj - proj.min()) / (proj.max() - proj.min() + 1e-9)
    idx = proj * (len(cols) - 1)
    i0 = np.clip(np.floor(idx).astype(int), 0, len(cols) - 1)
    i1 = np.clip(i0 + 1, 0, len(cols) - 1)
    f = (idx - i0)[..., None]
    arr = cols[i0] * (1 - f) + cols[i1] * f
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def _background(spec, W, H, t: float = 0.0) -> Image.Image:
    if spec is None:
        return Image.new("RGBA", (W, H), (0, 0, 0, 255))
    if isinstance(spec, str) and spec.startswith("#"):
        return Image.new("RGBA", (W, H), _color(spec))
    if isinstance(spec, str):
        return _cover(_load_image(spec), W, H)
    if "gradient" in spec:
        return _gradient((W, H), spec["gradient"], spec.get("angle", 90))
    if "image" in spec:
        return _cover(_load_image(spec["image"]), W, H)
    if "color" in spec:
        return Image.new("RGBA", (W, H), _color(spec["color"]))
    raise ValueError("background must be '#hex', an image path, {gradient:[..]}, {image:..} or {color:..}")


def _cover(im: Image.Image, W, H) -> Image.Image:
    s = max(W / im.width, H / im.height)
    r = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    x, y = (r.width - W) // 2, (r.height - H) // 2
    return r.crop((x, y, x + W, y + H))


# ---------------------------------------------------------------- camera
def camera_preset(name: str, duration: float, amount: float = 1.0) -> list[dict]:
    a = amount
    d = duration
    presets = {
        "static": [{"t": 0}],
        "dolly_in": [{"t": 0, "dolly": 0}, {"t": d, "dolly": 0.35 * a, "ease": "sine_in_out"}],
        "dolly_out": [{"t": 0, "dolly": 0.35 * a}, {"t": d, "dolly": 0, "ease": "sine_in_out"}],
        "zoom_in": [{"t": 0, "zoom": 1}, {"t": d, "zoom": 1 + 0.25 * a, "ease": "sine_in_out"}],
        "zoom_out": [{"t": 0, "zoom": 1 + 0.25 * a}, {"t": d, "zoom": 1, "ease": "sine_in_out"}],
        "pan_left": [{"t": 0, "x": 0.08 * a}, {"t": d, "x": -0.08 * a, "ease": "sine_in_out"}],
        "pan_right": [{"t": 0, "x": -0.08 * a}, {"t": d, "x": 0.08 * a, "ease": "sine_in_out"}],
        "tilt_up": [{"t": 0, "y": 0.06 * a}, {"t": d, "y": -0.06 * a, "ease": "sine_in_out"}],
        "tilt_down": [{"t": 0, "y": -0.06 * a}, {"t": d, "y": 0.06 * a, "ease": "sine_in_out"}],
        "truck_dolly": [{"t": 0, "x": -0.06 * a, "dolly": 0}, {"t": d, "x": 0.06 * a, "dolly": 0.25 * a, "ease": "sine_in_out"}],
        "crane_up": [{"t": 0, "y": 0.08 * a, "dolly": 0.1 * a}, {"t": d, "y": -0.08 * a, "dolly": 0, "ease": "sine_in_out"}],
        "push_rotate": [{"t": 0, "dolly": 0, "rot": -2 * a}, {"t": d, "dolly": 0.3 * a, "rot": 2 * a, "ease": "sine_in_out"}],
        "vertigo": [{"t": 0, "dolly": 0, "zoom": 1}, {"t": d, "dolly": 0.35 * a, "zoom": 0.7, "ease": "sine_in_out"}],
    }
    if name not in presets and name not in ("orbit", "handheld"):
        raise ValueError(f"unknown camera preset '{name}'. Options: {', '.join(CAMERA_PRESETS)}")
    return presets.get(name, [{"t": 0}])


CAMERA_PRESETS = ["static", "dolly_in", "dolly_out", "zoom_in", "zoom_out", "pan_left", "pan_right", "tilt_up",
                  "tilt_down", "truck_dolly", "crane_up", "push_rotate", "vertigo", "orbit", "handheld"]


def camera_state(cam: dict, t: float, duration: float) -> dict:
    keys = cam.get("keys") or camera_preset(cam.get("preset", "static"), duration, cam.get("amount", 1.0))
    st = {p: M.keyframe_value(keys, t, p, dflt) for p, dflt in
          (("x", 0.0), ("y", 0.0), ("zoom", 1.0), ("dolly", 0.0), ("rot", 0.0))}
    a = cam.get("amount", 1.0)
    if cam.get("preset") == "orbit":
        ph = 2 * math.pi * t / max(duration, 0.1)
        st["x"] += 0.06 * a * math.sin(ph)
        st["y"] += 0.025 * a * (1 - math.cos(ph))
    shake = cam.get("shake", 0.0) + (0.6 * a if cam.get("preset") == "handheld" else 0)
    if shake:
        st["x"] += M._noise(t * 1.3, 21) * 0.006 * shake
        st["y"] += M._noise(t * 1.1, 37) * 0.006 * shake
        st["rot"] += M._noise(t * 0.9, 53) * 0.4 * shake
    return st


def camera_matrix(st: dict, depth: float, W: int, H: int) -> np.ndarray | None:
    depth = max(depth, 0.05)
    if depth - st["dolly"] <= 0.05:
        return None  # layer is behind the camera
    s = st["zoom"] * depth / (depth - st["dolly"])
    cx, cy = W / 2, H / 2
    return _T(cx, cy) @ _S(s, s) @ _R(st["rot"]) @ _T(-cx - st["x"] * W / depth, -cy - st["y"] * H / depth)


# ---------------------------------------------------------------- particles
def _draw_particles(canvas: Image.Image, spec: dict, t: float, cam: dict, W: int, H: int) -> None:
    kind = spec.get("kind", "snow")
    n = int(spec.get("count", 80))
    rng = random.Random(spec.get("seed", 7))
    speed = spec.get("speed", 1.0)
    base_col = spec.get("color")
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    dmin, dmax = spec.get("depth_range", [0.6, 3.0])
    palette = ["#ff4d6d", "#ffd166", "#06d6a0", "#118ab2", "#ef476f", "#f8961e", "#9b5de5"]
    for i in range(n):
        depth = rng.uniform(dmin, dmax)
        x0, y0, ph, sz = rng.random(), rng.random(), rng.random() * 6.28, rng.uniform(0.6, 1.4)
        k = 1 / depth
        if kind == "rain":
            y = (y0 + t * speed * 1.6 * k) % 1.1 - 0.05
            x = x0 + 0.05 * y
        elif kind in ("bubbles", "embers"):
            y = 1.05 - (y0 + t * speed * 0.12 * k) % 1.1
            x = x0 + 0.02 * math.sin(t * 2 + ph)
        elif kind in ("dust", "sparkle", "stars", "fireflies"):
            x = x0 + 0.02 * math.sin(t * 0.3 * speed + ph)
            y = y0 + 0.02 * math.cos(t * 0.25 * speed + ph)
        else:  # snow, petals, confetti, leaves
            y = (y0 + t * speed * 0.15 * k) % 1.1 - 0.05
            x = x0 + 0.03 * math.sin(t * 1.2 * speed + ph)
        x = (x - cam["x"] / depth) % 1.0
        y = y - cam["y"] / depth
        px, py = x * W, y * H
        r = max(1.0, sz * k * W * spec.get("size", 0.006))
        col = _color(base_col) if base_col else (255, 255, 255, 255)
        alpha = int(255 * min(1.0, 0.35 + 0.65 * k) * spec.get("opacity", 1.0))
        if kind == "rain":
            d.line([px, py, px + r * 0.6, py + r * 8], fill=col[:3] + (int(alpha * 0.6),), width=max(1, int(r * 0.4)))
        elif kind in ("sparkle", "stars", "fireflies"):
            tw = 0.5 + 0.5 * math.sin(t * 4 * speed + ph * 3)
            a2 = int(alpha * tw)
            if kind == "fireflies":
                col = _color(base_col or "#fff6a0")
                d.ellipse([px - r * 2, py - r * 2, px + r * 2, py + r * 2], fill=col[:3] + (a2 // 4,))
            d.ellipse([px - r, py - r, px + r, py + r], fill=col[:3] + (a2,))
            if kind == "sparkle":
                d.line([px - r * 3, py, px + r * 3, py], fill=col[:3] + (a2,), width=1)
                d.line([px, py - r * 3, px, py + r * 3], fill=col[:3] + (a2,), width=1)
        elif kind == "bubbles":
            d.ellipse([px - r * 2, py - r * 2, px + r * 2, py + r * 2], outline=col[:3] + (alpha,), width=max(1, int(r / 3)))
        elif kind in ("confetti", "petals", "leaves"):
            c = _color(base_col) if base_col else _color(palette[i % len(palette)] if kind == "confetti"
                                                          else "#ffb7c5" if kind == "petals" else "#d98e04")
            ang = t * 3 * speed + ph
            w2, h2 = r * 2.2, r * (1.2 if kind == "confetti" else 1.6) * abs(math.cos(ang))
            pts = [(px + math.cos(ang) * dx - math.sin(ang) * dy, py + math.sin(ang) * dx + math.cos(ang) * dy)
                   for dx, dy in ((-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2))]
            d.polygon(pts, fill=c[:3] + (alpha,))
        else:
            d.ellipse([px - r, py - r, px + r, py + r], fill=col[:3] + (alpha,))
    if spec.get("blur"):
        over = over.filter(ImageFilter.GaussianBlur(spec["blur"]))
    canvas.alpha_composite(over)


# ---------------------------------------------------------------- scene
class Scene:
    def __init__(self, scene: dict | str):
        self.base = Path.cwd()
        if isinstance(scene, str):
            p = Path(scene).expanduser()
            if p.exists():
                self.base = p.resolve().parent
                scene = json.loads(p.read_text(encoding="utf-8"))
            else:
                scene = json.loads(scene)
        scene = self._resolve_paths(dict(scene))
        self.s = scene
        self.W = int(scene.get("width", 1080))
        self.H = int(scene.get("height", 1920))
        self.fps = int(scene.get("fps", 30))
        self.audio = scene.get("audio")
        dur = scene.get("duration", "auto")
        if dur in (None, "auto"):
            dur = probe_duration(self.audio) + 0.4 if self.audio else 5.0
        self.duration = float(dur)
        self.cam = scene.get("camera", {}) or {}
        self.timeline = scene.get("timeline")
        if isinstance(self.timeline, str):
            self.timeline = json.loads(Path(self.timeline).expanduser().read_text(encoding="utf-8"))
        self.bg_spec = scene.get("background", "#101820")
        self.bg = _background(self.bg_spec, self.W, self.H)
        self.layers = [dict(l) for l in scene.get("layers", [])]
        self.by_id = {l.get("id", f"layer{i}"): l for i, l in enumerate(self.layers)}
        for i, l in enumerate(self.layers):
            l.setdefault("id", f"layer{i}")
            self._prepare(l)
        self.post = scene.get("post", {}) or {}
        self._vignette = None
        self.set_captions(scene.get("subtitles"), scene.get("subtitle_style") or {})

    # -- captions (drawn with Pillow + raqm so Bangla / Hindi / Arabic shape correctly)
    def set_captions(self, srt, style: dict | None = None) -> None:
        self.captions = parse_srt(srt) if srt else []
        self.cap_style = style or {}
        self._cap_cache: dict = {}

    def _draw_caption(self, canvas: Image.Image, t: float) -> None:
        for i, (a, b, text) in enumerate(self.captions):
            if a <= t <= b:
                break
        else:
            return
        im = self._cap_cache.get(i)
        if im is None:
            im = caption_image(text, self.W, self.H, self.cap_style)
            self._cap_cache[i] = im
        y = float(self.cap_style.get("y", 0.8))
        k = min(1.0, (t - a) / 0.12)  # quick pop-in
        if k < 1:
            s = 0.85 + 0.15 * k
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
        canvas.alpha_composite(im, (int(self.W / 2 - im.width / 2), int(y * self.H - im.height / 2)))

    _PATH_KEYS = ("src", "talk_audio", "lipsync", "image")

    def _res(self, v):
        if not isinstance(v, str) or v.startswith("#") or not v:
            return v
        if v.startswith(("http://", "https://")):
            return resolve_input(v)
        p = Path(v).expanduser()
        if not p.is_absolute() and (self.base / p).exists():
            return str(self.base / p)
        return resolve_input(str(p))

    def _resolve_paths(self, sc: dict) -> dict:
        for k in ("audio", "subtitles", "timeline"):
            if isinstance(sc.get(k), str):
                sc[k] = self._res(sc[k])
        bg = sc.get("background")
        if isinstance(bg, str):
            sc["background"] = self._res(bg)
        elif isinstance(bg, dict) and bg.get("image"):
            sc["background"] = {**bg, "image": self._res(bg["image"])}
        layers = []
        for l in sc.get("layers", []):
            l = dict(l)
            for k in self._PATH_KEYS:
                if k in l:
                    l[k] = self._res(l[k])
            if isinstance(l.get("mouths"), dict):
                l["mouths"] = {k: self._res(v) for k, v in l["mouths"].items()}
            if isinstance(l.get("blink"), dict) and l["blink"].get("image"):
                l["blink"] = {**l["blink"], "image": self._res(l["blink"]["image"])}
            layers.append(l)
        sc["layers"] = layers
        return sc

    # -- per-layer setup
    def _prepare(self, l: dict) -> None:
        typ = l.get("type", "image" if "src" in l else "text" if "text" in l else "shape" if "shape" in l else "group")
        l["type"] = typ
        parent = self.by_id.get(l.get("parent")) if l.get("parent") else None
        ref_w = self.W if parent is None else None
        if typ == "image" or typ == "character":
            im = _load_image(l["src"])
            if l.get("crop"):
                c = l["crop"]
                im = im.crop((int(c[0] * im.width), int(c[1] * im.height), int(c[2] * im.width), int(c[3] * im.height)))
            l["_img"] = im
        elif typ == "text":
            l["_img"] = self._text_img(l, l["text"])
        elif typ == "shape":
            l["_img"] = render_shape(l, self.W, self.H)
        elif typ == "group":
            sz = l.get("size", [10, 10])
            l["_img"] = Image.new("RGBA", (int(sz[0]), int(sz[1])), (0, 0, 0, 0))
        elif typ == "particles":
            return
        else:
            raise ValueError(f"unknown layer type '{typ}'")
        im = l["_img"]
        # base scale
        if "width" in l:
            pw = self.W if parent is None else parent["_img"].width
            base = l["width"] * pw / im.width
        elif "height" in l:
            ph = self.H if parent is None else parent["_img"].height
            base = l["height"] * ph / im.height
        else:
            base = float(l.get("scale", 1.0))
        # pre-shrink huge images (speed) while keeping headroom for zoom
        if ref_w and typ in ("image", "character") and base < 0.6 and not l.get("children_ref"):
            f = min(1.0, base * 1.6)
            if f < 0.95:
                l["_img"] = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.LANCZOS)
                base /= f
        l["_base"] = base
        l["_motions"] = self._parse_motions(l.get("motion"))
        # lip-sync
        if l.get("lipsync") or l.get("talk_audio"):
            if l.get("lipsync"):
                data = json.loads(Path(l["lipsync"]).expanduser().read_text(encoding="utf-8"))
                frames = data.get("frames")
                fps = data.get("metadata", {}).get("fps", data.get("fps", 24))
            else:
                data = analyze(l["talk_audio"], fps=self.fps)
                frames, fps = data["frames"], data["fps"]
            l["_lip"] = (frames, fps)
        if l.get("mouths"):
            l["_mouths"] = {k: _load_image(v) for k, v in l["mouths"].items()}
        if isinstance(l.get("blink"), dict) and l["blink"].get("image"):
            l["_blink_img"] = _load_image(l["blink"]["image"]).resize(l["_img"].size, Image.LANCZOS)

    def _text_img(self, l: dict, text: str) -> Image.Image:
        return render_text(text, size=int(l.get("size", 0.045) * self.H if l.get("size", 80) <= 1 else l.get("size", 80)),
                           color=l.get("color", "#ffffff"), font=l.get("font"), stroke=int(l.get("stroke", 0)),
                           stroke_color=l.get("stroke_color", "#000000"), bg=l.get("bg"), padding=int(l.get("padding", 0)),
                           align=l.get("align", "center"), shadow=l.get("shadow", False),
                           max_width=int(l["max_width"] * self.W) if l.get("max_width") else None)

    @staticmethod
    def _parse_motions(m) -> list[dict]:
        if not m:
            return []
        if isinstance(m, str):
            return [{"preset": p.strip()} for p in m.split(",") if p.strip()]
        if isinstance(m, dict):
            return [m]
        return [x if isinstance(x, dict) else {"preset": x} for x in m]

    # -- timing helpers
    def _speaking(self, l: dict, t: float) -> bool:
        if not self.timeline or not l.get("speaker"):
            return True
        return any(seg["speaker"] == l["speaker"] and seg["start"] <= t <= seg["end"] for seg in self.timeline)

    def _mouth_state(self, l: dict, t: float) -> tuple[str, float]:
        if "_lip" not in l:
            return "rest", 0.0
        frames, fps = l["_lip"]
        off = float(l.get("lipsync_offset", 0.0))
        i = int((t - off) * fps)
        if i < 0 or i >= len(frames) or not self._speaking(l, t):
            return "rest", 0.0
        f = frames[i]
        return f["shape"], float(f.get("open", OPENNESS.get(f["shape"], 0.5)))

    # -- transforms
    def _local_delta(self, l: dict, t: float) -> M.T:
        im = l["_img"]
        unit = max(im.width, im.height) * l["_base"]
        tr = M.T()
        lt = t - float(l.get("start", 0))
        for mo in l["_motions"]:
            if mo.get("start") is not None and t < mo["start"]:
                continue
            if mo.get("end") is not None and t > mo["end"]:
                continue
            if mo.get("when") == "talking" and self._mouth_state(l, t)[0] == "rest":
                continue
            tr = tr.combine(M.preset(mo.get("preset", "none"), lt + mo.get("phase", 0), mo.get("amount", 1.0),
                                     mo.get("speed", 1.0), unit, seed=hash(l["id"]) % 997))
        if l.get("talk_motion") and self._mouth_state(l, t)[0] != "rest":
            tr = tr.combine(M.preset("talk", lt, l.get("talk_motion_amount", 1.0), 1.0, unit))
        start, end = float(l.get("start", 0)), float(l.get("end", self.duration + 1))
        W, H = (self.W, self.H)
        for key, entering in (("enter", True), ("exit", False)):
            spec = l.get(key)
            if not spec:
                continue
            if isinstance(spec, str):
                spec = {"type": spec}
            dur = float(spec.get("duration", 0.6))
            if entering:
                s0 = start + float(spec.get("delay", 0))
                p = (t - s0) / dur
                if p < 1:
                    tr = tr.combine(M.transition(spec.get("type", "fade"), max(p, 0), unit, (W, H), True, spec.get("ease", "")))
                    if p < 0:
                        tr.opacity = 0
            else:
                s0 = min(end, self.duration) - dur
                p = (t - s0) / dur
                if p > 0:
                    tr = tr.combine(M.transition(spec.get("type", "fade"), min(p, 1), unit, (W, H), False, spec.get("ease", "")))
        return tr

    def _layer_matrix(self, l: dict, t: float, depth_out: list) -> tuple[np.ndarray, float]:
        parent = self.by_id.get(l.get("parent")) if l.get("parent") else None
        keys = l.get("keys", [])
        x = M.keyframe_value(keys, t, "x", float(l.get("x", 0.5)))
        y = M.keyframe_value(keys, t, "y", float(l.get("y", 0.5)))
        rot = M.keyframe_value(keys, t, "rot", float(l.get("rot", 0)))
        sc = M.keyframe_value(keys, t, "scale", 1.0)
        op = M.keyframe_value(keys, t, "opacity", float(l.get("opacity", 1.0)))
        depth = M.keyframe_value(keys, t, "depth", float(l.get("depth", 1.0)))
        path = l.get("path")
        if path:
            ps = float(path.get("start", l.get("start", 0)))
            pd = float(path.get("duration", self.duration - ps))
            u = (t - ps) / max(pd, 1e-3)
            if path.get("loop"):
                u = u % 1.0
            u = M.ease(path.get("ease", "ease_in_out"), u)
            px, py, ang = M.catmull_rom(path["points"], u, path.get("closed", False))
            x, y = px, py
            if path.get("orient"):
                rot += ang
            if path.get("face_direction"):  # flip sprite to face travel direction
                l["_face"] = -1 if 90 < abs(ang) < 270 else 1
        d = self._local_delta(l, t)
        im = l["_img"]
        ax, ay = l.get("anchor", [0.5, 0.5])
        piv = (ax * im.width, ay * im.height)
        flip = -1 if l.get("mirror") else 1
        flip *= l.get("_face", 1)
        s = l["_base"] * sc
        if parent is None:
            pos = (x * self.W + d.x, y * self.H + d.y)
            Mx = _T(*pos) @ _R(rot + d.rot) @ _S(s * d.sx * flip, s * d.sy) @ _T(-piv[0], -piv[1])
            depth_out.append(depth)
            return Mx, op * d.opacity
        pm, pop = self._layer_matrix(parent, t, depth_out)
        pim = parent["_img"]
        pos = (x * pim.width + d.x / max(parent["_base"], 1e-6), y * pim.height + d.y / max(parent["_base"], 1e-6))
        Mx = pm @ _T(*pos) @ _R(rot + d.rot) @ _S(s * d.sx * flip, s * d.sy) @ _T(-piv[0], -piv[1])
        return Mx, pop * op * d.opacity

    # -- per-frame layer image (mouths, blinks, typewriter)
    def _layer_image(self, l: dict, t: float) -> Image.Image:
        im = l["_img"]
        if l["type"] == "text" and l.get("reveal"):
            rv = l["reveal"] if isinstance(l["reveal"], dict) else {"type": l["reveal"]}
            lt = t - float(l.get("start", 0)) - float(rv.get("delay", 0))
            if rv.get("type") == "words":
                words = str(l["text"]).split(" ")
                n = int(max(lt, 0) * rv.get("rate", 3)) + 1
                txt = " ".join(words[:min(n, len(words))])
            else:
                n = int(max(lt, 0) * rv.get("rate", 18))
                txt = str(l["text"])[:n]
            key = ("_rev", txt)
            cache = l.setdefault("_rev_cache", {})
            if key not in cache:
                full = l["_img"]
                part = self._text_img(l, txt) if txt else Image.new("RGBA", (2, 2), (0, 0, 0, 0))
                canvas = Image.new("RGBA", full.size, (0, 0, 0, 0))
                al = l.get("align", "center")
                ox = 0 if al == "left" else (full.width - part.width) // 2 if al == "center" else full.width - part.width
                canvas.alpha_composite(part.crop((0, 0, min(part.width, full.width), min(part.height, full.height))), (max(ox, 0), 0))
                cache[key] = canvas
            return cache[key]
        need_mouth = "_lip" in l and (l.get("mouths") or l.get("mouth"))
        blink = l.get("blink")
        blinking = False
        if blink:
            b = blink if isinstance(blink, dict) else {}
            every = float(b.get("every", 3.8))
            rng = random.Random(hash(l["id"]) % 1000)
            k = int(t / every)
            offset = random.Random(k * 31 + rng.randint(0, 99)).uniform(0, every * 0.6)
            blinking = 0 <= (t - k * every - offset) < float(b.get("duration", 0.14))
        if not need_mouth and not blinking:
            return im
        im = l["_blink_img"] if blinking and "_blink_img" in l else im.copy()
        if blinking and "_blink_img" not in l:
            b = blink if isinstance(blink, dict) else {}
            d = ImageDraw.Draw(im)
            lid = _color(b.get("color", "#f1c7a3"))
            line = _color(b.get("line_color", "#2b1a12"))
            for e in b.get("eyes", []):
                cx, cy = e["x"] * im.width, e["y"] * im.height
                rx = e.get("r", 0.04) * im.width
                ry = e.get("ry", e.get("r", 0.04)) * im.width
                d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=lid)
                d.arc([cx - rx, cy - ry * 0.6, cx + rx, cy + ry * 0.6], 10, 170, fill=line, width=max(2, int(rx * 0.18)))
            if im is l["_img"]:
                im = im.copy()
        if need_mouth:
            if im is l["_img"]:
                im = im.copy()
            shape, opn = self._mouth_state(l, t)
            if l.get("mouths"):
                self._paste_mouth_image(l, im, shape)
            else:
                self._draw_mouth(l, im, shape, opn)
        return im

    def _paste_mouth_image(self, l, im, shape):
        mouths = l["_mouths"]
        fallback = {"wide": ["open"], "round": ["open", "small"], "pucker": ["round", "small"], "teeth": ["small"],
                    "closed": ["rest"], "small": ["open", "rest"], "open": ["wide", "small"], "rest": ["closed"]}
        key = shape if shape in mouths else next((k for k in fallback.get(shape, []) if k in mouths), None)
        if not key:
            return
        mi = mouths[key]
        mx, my = l.get("mouth_pos", [0.5, 0.62])
        mw = l.get("mouth_width", 0.18) * im.width
        r = mi.resize((max(1, int(mw)), max(1, int(mw * mi.height / mi.width))), Image.LANCZOS)
        im.alpha_composite(r, (int(mx * im.width - r.width / 2), int(my * im.height - r.height / 2)))

    def _draw_mouth(self, l, im, shape, opn):
        m = l.get("mouth") if isinstance(l.get("mouth"), dict) else {}
        cx, cy = m.get("x", 0.5) * im.width, m.get("y", 0.62) * im.height
        w = m.get("width", 0.12) * im.width
        d = ImageDraw.Draw(im)
        line = _color(m.get("line", "#3a1010"))
        if shape in ("rest", "closed") or opn < 0.06:
            if m.get("cover"):  # paint over the image's own mouth with skin color first
                d.ellipse([cx - w * 0.6, cy - w * 0.35, cx + w * 0.6, cy + w * 0.35], fill=_color(m["cover"]))
            if not m.get("hide_closed"):
                d.arc([cx - w / 2, cy - w * 0.25, cx + w / 2, cy + w * 0.12], 20, 160, fill=line, width=max(2, int(w * 0.07)))
            return
        shape_w = {"round": 0.55, "pucker": 0.4, "wide": 1.0, "open": 0.85, "small": 0.7, "teeth": 0.8}.get(shape, 0.8)
        mw = w * shape_w
        mh = w * (0.15 + 0.6 * opn) * (1.25 if shape in ("round", "pucker") else 1)
        if m.get("cover"):
            d.ellipse([cx - w * 0.6, cy - w * 0.35, cx + w * 0.6, cy + w * 0.35], fill=_color(m["cover"]))
        box = [cx - mw / 2, cy - mh / 2, cx + mw / 2, cy + mh / 2]
        d.ellipse(box, fill=_color(m.get("color", "#5a1414")), outline=line, width=max(2, int(w * 0.05)))
        if shape in ("teeth", "wide", "open") and mh > w * 0.2:
            d.chord([box[0] + mw * 0.12, box[1] + 1, box[2] - mw * 0.12, box[1] + mh * 0.5], 180, 360, fill=_color(m.get("teeth", "#fbfbf6")))
        if mh > w * 0.3:
            d.ellipse([cx - mw * 0.28, cy + mh * 0.05, cx + mw * 0.28, cy + mh / 2 - 2], fill=_color(m.get("tongue", "#d9534f")))

    # -- render one frame
    def frame(self, t: float) -> Image.Image:
        W, H = self.W, self.H
        canvas = self.bg.copy()
        cam = camera_state(self.cam, t, self.duration)
        items = []
        for idx, l in enumerate(self.layers):
            if l.get("hidden"):
                continue
            if not (float(l.get("start", 0)) <= t <= float(l.get("end", self.duration + 1))):
                continue
            if l["type"] == "particles":
                items.append((float(l.get("z", l.get("depth_sort", 2.0))), idx, l, None, None, None))
                continue
            dep: list = []
            Mx, op = self._layer_matrix(l, t, dep)
            depth = dep[0] if dep else 1.0
            items.append((float(l.get("z", depth)), idx, l, Mx, op, depth))
        # far (large depth) first; same depth keeps list order
        items.sort(key=lambda it: (-it[0], it[1]))
        for z, idx, l, Mx, op, depth in items:
            if l["type"] == "particles":
                _draw_particles(canvas, l, t, cam, W, H)
                continue
            if l["type"] == "group" or op <= 0.003:
                continue
            C = camera_matrix(cam, depth, W, H) if not l.get("fixed") else np.eye(3)
            if C is None:
                continue
            F = C @ Mx
            img = self._layer_image(l, t)
            blur = float(l.get("blur", 0))
            if self.cam.get("focus") is not None and not l.get("fixed"):
                blur += abs(1 / max(depth, 0.05) - 1 / float(self.cam["focus"])) * float(self.cam.get("aperture", 6))
            self._composite(canvas, img, F, op, blur, l)
        self._post(canvas, t)
        if self.captions:
            self._draw_caption(canvas, t)
        return canvas

    def _composite(self, canvas, img, F, op, blur, l):
        W, H = canvas.size
        w, h = img.size
        pad = 0
        if blur > 0.4:
            local = float(min(blur, 40.0) / max(float(abs(np.linalg.det(F[:2, :2]))) ** 0.5, 0.05))
            local = round(local * 2) / 2  # quantise so the cache hits
            pad = int(local * 3) + 2
            cache = l.setdefault("_blur_cache", {}) if l and img is l.get("_img") else None
            if cache is not None and local in cache:
                img = cache[local]
            else:
                big = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
                big.paste(img, (pad, pad))
                img = big.filter(ImageFilter.GaussianBlur(local))
                if cache is not None:
                    if len(cache) > 24:
                        cache.clear()
                    cache[local] = img
            F = F @ _T(-pad, -pad)
            w, h = img.size
        if l.get("shadow"):
            sh = l["shadow"] if isinstance(l["shadow"], dict) else {}
            key = (img.size, pad)
            shadow = l.get("_shadow", {}).get(key)
            if shadow is None:
                a = img.getchannel("A").point(lambda v: int(v * sh.get("opacity", 0.45)))
                shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
                shadow.putalpha(a)
                shadow = shadow.filter(ImageFilter.GaussianBlur(sh.get("blur", 8)))
                l.setdefault("_shadow", {})[key] = shadow
            off = sh.get("offset", [0.01, 0.015])
            self._composite(canvas, shadow, _T(off[0] * W, off[1] * H) @ F, op, 0, {})
        corners = F @ np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]], dtype=float)
        x0, y0 = math.floor(corners[0].min()), math.floor(corners[1].min())
        x1, y1 = math.ceil(corners[0].max()), math.ceil(corners[1].max())
        x0c, y0c, x1c, y1c = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
        if x1c <= x0c or y1c <= y0c:
            return
        inv = np.linalg.inv(F @ np.eye(3)) @ _T(x0c, y0c)
        data = tuple(inv[:2].flatten())
        src = img.convert("RGBa")
        out = src.transform((x1c - x0c, y1c - y0c), Image.AFFINE, data, resample=Image.BILINEAR).convert("RGBA")
        if op < 0.999:
            a = out.getchannel("A").point(lambda v: int(v * op))
            out.putalpha(a)
        if l.get("blend") == "add":
            region = canvas.crop((x0c, y0c, x1c, y1c))
            arr = np.minimum(np.asarray(region, dtype=np.int32)[..., :3] +
                             (np.asarray(out, dtype=np.int32)[..., :3] * (np.asarray(out)[..., 3:] / 255)).astype(np.int32), 255)
            region = Image.fromarray(np.dstack([arr, np.asarray(region)[..., 3]]).astype(np.uint8), "RGBA")
            canvas.paste(region, (x0c, y0c))
        else:
            canvas.alpha_composite(out, (x0c, y0c))

    def _post(self, canvas: Image.Image, t: float) -> None:
        p = self.post
        if not p:
            return
        W, H = canvas.size
        if p.get("tint"):
            c = _color(p["tint"])
            canvas.alpha_composite(Image.new("RGBA", (W, H), c[:3] + (int(255 * p.get("tint_amount", 0.15)),)))
        if p.get("vignette"):
            if self._vignette is None:
                yy, xx = np.mgrid[0:H, 0:W]
                r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
                a = np.clip((r - 0.45) / 0.55, 0, 1) ** 1.6 * 255 * float(p["vignette"])
                v = np.zeros((H, W, 4), np.uint8)
                v[..., 3] = a.astype(np.uint8)
                self._vignette = Image.fromarray(v, "RGBA")
            canvas.alpha_composite(self._vignette)
        if p.get("grain"):
            g = np.random.default_rng(int(t * 1000)).normal(0, 255 * float(p["grain"]), (H // 2, W // 2))
            g = Image.fromarray(np.clip(128 + g, 0, 255).astype(np.uint8), "L").resize((W, H))
            arr = np.asarray(canvas).astype(np.int16)
            arr[..., :3] += (np.asarray(g, np.int16)[..., None] - 128)
            canvas.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))
        if p.get("letterbox"):
            bh = int(H * float(p["letterbox"]) / 2)
            d = ImageDraw.Draw(canvas)
            d.rectangle([0, 0, W, bh], fill=(0, 0, 0, 255))
            d.rectangle([0, H - bh, W, H], fill=(0, 0, 0, 255))


# ---------------------------------------------------------------- output
def preview(scene: dict | str, times: list[float] | None = None, output: str | None = None, max_side: int = 540) -> list[str]:
    sc = Scene(scene)
    times = times or [0.0, sc.duration / 2, max(sc.duration - 0.05, 0)]
    res = []
    for t in times:
        im = sc.frame(float(t)).convert("RGB")
        k = max_side / max(im.size)
        if k < 1:
            im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        if len(times) == 1:
            p = out_path("preview", "png", output)
        else:
            p = out_path(f"preview-t{t:.2f}", "png", None if not output else Path(output).stem + f"-t{t:.2f}.png")
        im.save(p)
        res.append(str(p))
    return res


def contact_sheet(paths: list[str], output: str | None = None) -> str:
    ims = [Image.open(p) for p in paths]
    h = max(i.height for i in ims)
    w = sum(i.width for i in ims) + 10 * (len(ims) - 1)
    sheet = Image.new("RGB", (w, h), (30, 30, 30))
    x = 0
    for i in ims:
        sheet.paste(i, (x, 0))
        x += i.width + 10
    p = out_path("contact", "png", output)
    sheet.save(p)
    return str(p)


def render(scene: dict | str, output: str | None = None, fmt: str = "mp4", subtitles: str | None = None,
           quality: str = "high", start: float = 0.0, end: float | None = None) -> dict:
    sc = Scene(scene)
    W, H, fps = sc.W, sc.H, sc.fps
    end = min(end if end is not None else sc.duration, sc.duration)
    nframes = max(1, int(round((end - start) * fps)))
    alpha = fmt in ("webm", "mov") and sc.s.get("transparent")
    if alpha:
        sc.bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dst = out_path("render", fmt, output)
    crf = {"draft": "28", "medium": "22", "high": "18"}.get(quality, "18")
    preset = {"draft": "ultrafast", "medium": "fast", "high": "medium"}.get(quality, "medium")

    if fmt == "png":
        folder = dst.with_suffix("")
        folder.mkdir(parents=True, exist_ok=True)
        for i in range(nframes):
            sc.frame(start + i / fps).save(folder / f"frame_{i:05d}.png")
        return {"frames_dir": str(folder), "frames": nframes, "fps": fps, "width": W, "height": H}

    pix_in = "rgba"
    cmd = [need_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix_in,
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    has_audio = bool(sc.audio) and fmt != "gif"
    if has_audio:
        cmd += ["-ss", str(start), "-i", str(Path(sc.audio).expanduser())]
    vf: list[str] = []
    sub = subtitles or sc.s.get("subtitles")
    if subtitles:
        sc.s["subtitles"] = subtitles
        sc.set_captions(subtitles, sc.s.get("subtitle_style") or {})
    if fmt == "mp4":
        if vf:
            cmd += ["-vf", ",".join(vf)]
        cmd += ["-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    elif fmt == "webm":
        if vf:
            cmd += ["-vf", ",".join(vf)]
        cmd += ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "30", "-pix_fmt", "yuva420p" if alpha else "yuv420p"]
    elif fmt == "mov":
        cmd += ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    elif fmt == "gif":
        gw = min(W, 540)
        cmd += ["-vf", f"fps={min(fps, 15)},scale={gw}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=200[p];[b][p]paletteuse=dither=bayer"]
    else:
        raise ValueError("fmt must be mp4, webm, mov, gif or png")
    if has_audio:
        cmd += ["-map", "0:v", "-map", "1:a", "-c:a", "aac" if fmt in ("mp4", "mov") else "libopus", "-b:a", "192k", "-shortest"]
    if fmt != "gif" and has_audio:
        cmd = cmd[:-1]  # drop -shortest; we control frame count
        cmd += ["-t", f"{nframes / fps:.3f}"]
    cmd.append(str(dst))
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    times = [start + i / fps for i in range(nframes)]
    workers = int(os.environ.get("MOTIONVOICE_WORKERS", "0")) or max(1, min(8, (os.cpu_count() or 2) - 1))
    try:
        if workers > 1 and nframes > 20:
            global _WSCENE
            if os.name == "nt":  # Windows: spawn, rebuild the scene in each worker
                pool = mp.get_context("spawn").Pool(workers, initializer=_worker_init, initargs=(sc.s, str(sc.base), alpha))
            else:  # fork: workers inherit the already-loaded scene
                _WSCENE = sc
                pool = mp.get_context("fork").Pool(workers)
            with pool:
                for buf in pool.imap(_worker_frame, times, chunksize=4):
                    proc.stdin.write(buf)
        else:
            for t in times:
                proc.stdin.write(sc.frame(t).tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg encode failed: " + err[-1500:])
    return {"video": str(dst), "frames": nframes, "fps": fps, "width": W, "height": H,
            "duration": round(nframes / fps, 3), "audio": sc.audio, "subtitles": sub}


_WSCENE: "Scene | None" = None


def _worker_init(scene: dict, base: str, alpha: bool) -> None:
    global _WSCENE
    import os as _os
    _os.chdir(base)
    _WSCENE = Scene(scene)
    if alpha:
        _WSCENE.bg = Image.new("RGBA", (_WSCENE.W, _WSCENE.H), (0, 0, 0, 0))


def _worker_frame(t: float) -> bytes:
    return _WSCENE.frame(t).tobytes()


def subtitle_filter(srt: str, style: dict, H: int, start: float = 0.0) -> str:
    font_path = find_font(style.get("font"))
    fontname, fontsdir = "Arial", None
    if font_path:
        try:
            fontname = ImageFont.truetype(font_path, 20).getname()[0]
            fontsdir = str(Path(font_path).parent)
        except Exception:
            pass
    size = int(style.get("size", 0.032) * 288) if style.get("size", 0.032) < 1 else int(style["size"])
    prim = _ass_color(style.get("color", "#ffffff"))
    outl = _ass_color(style.get("outline_color", "#000000"))
    margin = int(style.get("margin_v", 0.12) * 288)
    fs = (f"FontName={fontname},FontSize={size},PrimaryColour={prim},OutlineColour={outl},BorderStyle=1,"
          f"Outline={style.get('outline', 2)},Shadow={style.get('shadow', 1)},Bold={1 if style.get('bold', True) else 0},"
          f"Alignment={style.get('alignment', 2)},MarginV={margin}")
    esc = str(Path(srt).expanduser()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    f = f"subtitles='{esc}':force_style='{fs}'"
    if fontsdir:
        f += f":fontsdir='{fontsdir.replace(chr(92), '/').replace(':', chr(92) + ':')}'"
    if start:
        f = f"setpts=PTS+{start}/TB,{f},setpts=PTS-STARTPTS"
    return f


def parse_srt(path) -> list[tuple[float, float, str]]:
    import re
    txt = Path(path).expanduser().read_text(encoding="utf-8-sig")
    out = []
    for block in re.split(r"\n\s*\n", txt.strip()):
        lines = [ln for ln in block.strip().splitlines() if ln.strip()]
        for j, ln in enumerate(lines):
            m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", ln)
            if m:
                g = [int(x) for x in m.groups()]
                a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                out.append((a, b, "\n".join(lines[j + 1:])))
                break
    return out


def caption_image(text: str, W: int, H: int, style: dict) -> Image.Image:
    size = style.get("size", 0.034)
    size = int(size * H) if size <= 1 else int(size)
    return render_text(text, size=size, color=style.get("color", "#ffffff"), font=style.get("font"),
                       stroke=int(style.get("stroke", max(3, size // 10))), stroke_color=style.get("stroke_color", "#000000"),
                       bg=style.get("bg"), padding=int(size * 0.3) if style.get("bg") else 0,
                       shadow=style.get("shadow", True), max_width=int(W * style.get("max_width", 0.86)))


def _ass_color(c) -> str:
    r, g, b, a = _color(c)
    return f"&H{255 - a:02X}{b:02X}{g:02X}{r:02X}"
