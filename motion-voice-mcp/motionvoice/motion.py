"""Movement engine: easing, keyframes, spline paths, looping motion presets and entrance/exit animations.

Every motion produces a Transform delta that the renderer adds/multiplies onto a layer:
  x, y   offset in px          rot   degrees (clockwise)
  sx, sy scale multipliers     opacity multiplier 0..1
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass


# ---------------------------------------------------------------- easing
def _bounce_out(t: float) -> float:
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


EASINGS = {
    "linear": lambda t: t,
    "ease_in": lambda t: t * t,
    "ease_out": lambda t: 1 - (1 - t) ** 2,
    "ease_in_out": lambda t: 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2,
    "cubic_in": lambda t: t ** 3,
    "cubic_out": lambda t: 1 - (1 - t) ** 3,
    "cubic_in_out": lambda t: 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2,
    "sine_in_out": lambda t: -(math.cos(math.pi * t) - 1) / 2,
    "expo_out": lambda t: 1 if t >= 1 else 1 - 2 ** (-10 * t),
    "back_out": lambda t: 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2,
    "back_in": lambda t: 2.70158 * t ** 3 - 1.70158 * t ** 2,
    "elastic_out": lambda t: t if t in (0, 1) else 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1,
    "bounce_out": _bounce_out,
    "step": lambda t: 0.0 if t < 1 else 1.0,
}


def ease(name: str, t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return EASINGS.get(name or "ease_in_out", EASINGS["ease_in_out"])(t)


@dataclass
class T:
    x: float = 0.0
    y: float = 0.0
    rot: float = 0.0
    sx: float = 1.0
    sy: float = 1.0
    opacity: float = 1.0

    def combine(self, o: "T") -> "T":
        return T(self.x + o.x, self.y + o.y, self.rot + o.rot, self.sx * o.sx, self.sy * o.sy, self.opacity * o.opacity)


# ---------------------------------------------------------------- looping presets
def _noise(t: float, seed: int) -> float:
    """Smooth 1D value noise in [-1, 1]."""
    i = math.floor(t)
    f = t - i
    r = random.Random(seed * 9973 + i).uniform(-1, 1)
    r2 = random.Random(seed * 9973 + i + 1).uniform(-1, 1)
    u = f * f * (3 - 2 * f)
    return r + (r2 - r) * u


def preset(name: str, t: float, amount: float = 1.0, speed: float = 1.0, unit: float = 100.0, seed: int = 1) -> T:
    """Looping motion. `unit` ~ size of the layer in px so amounts scale with the object."""
    a, w = amount, speed
    tau = 2 * math.pi
    s = math.sin(tau * w * t)
    if name == "float":
        return T(y=-s * 0.08 * unit * a, rot=math.sin(tau * w * t * 0.5) * 1.5 * a)
    if name == "bob":
        return T(y=-abs(s) * 0.05 * unit * a)
    if name == "bounce":
        ph = (t * w) % 1
        h = 4 * ph * (1 - ph)
        squash = max(0.0, 1 - ph * 8) + max(0.0, (ph - 0.875) * 8)
        return T(y=-h * 0.35 * unit * a, sx=1 + 0.12 * a * squash, sy=1 - 0.12 * a * squash)
    if name == "jump":
        ph = (t * w) % 1
        if ph < 0.15:  # anticipation squash
            k = math.sin(ph / 0.15 * math.pi)
            return T(sx=1 + 0.15 * a * k, sy=1 - 0.15 * a * k)
        if ph < 0.75:
            q = (ph - 0.15) / 0.6
            return T(y=-4 * q * (1 - q) * 0.7 * unit * a, sx=1 - 0.06 * a, sy=1 + 0.08 * a)
        k = math.sin((ph - 0.75) / 0.25 * math.pi)
        return T(sx=1 + 0.12 * a * k, sy=1 - 0.12 * a * k)
    if name == "sway":
        return T(rot=s * 6 * a)
    if name == "pendulum":
        return T(rot=s * 20 * a)
    if name == "wave":
        return T(rot=s * 12 * a, y=-abs(s) * 0.02 * unit * a)
    if name == "nod":
        return T(rot=max(0.0, s) * 8 * a, y=max(0.0, s) * 0.02 * unit * a)
    if name == "headshake":
        return T(x=s * 0.04 * unit * a, rot=s * 3 * a)
    if name == "talk":
        return T(y=-abs(math.sin(tau * w * 2.2 * t)) * 0.012 * unit * a, rot=_noise(t * 1.5 * w, seed) * 2.2 * a)
    if name == "breathe":
        k = (math.sin(tau * w * 0.25 * t) + 1) / 2
        return T(sy=1 + 0.025 * a * k, sx=1 - 0.006 * a * k)
    if name == "idle":
        k = (math.sin(tau * w * 0.25 * t) + 1) / 2
        return T(sy=1 + 0.02 * a * k, rot=_noise(t * 0.4 * w, seed) * 1.5 * a, x=_noise(t * 0.3 * w, seed + 3) * 0.01 * unit * a)
    if name == "pulse":
        return T(sx=1 + 0.08 * a * (s + 1) / 2, sy=1 + 0.08 * a * (s + 1) / 2)
    if name == "heartbeat":
        ph = (t * w) % 1
        k = math.exp(-((ph - 0.1) / 0.05) ** 2) + 0.6 * math.exp(-((ph - 0.3) / 0.05) ** 2)
        return T(sx=1 + 0.15 * a * k, sy=1 + 0.15 * a * k)
    if name == "wobble" or name == "jelly":
        d = math.exp(-((t * w) % 1) * 3)
        k = math.sin(tau * 3 * w * t) * d
        return T(sx=1 + 0.12 * a * k, sy=1 - 0.12 * a * k)
    if name == "spin":
        return T(rot=360 * w * t * a)
    if name == "flip":
        return T(sx=math.cos(tau * w * t * 0.5) or 0.001)
    if name == "orbit":
        return T(x=math.cos(tau * w * t) * 0.4 * unit * a, y=s * 0.4 * unit * a)
    if name == "figure8" or name == "fly":
        return T(x=math.sin(tau * w * t) * 0.5 * unit * a, y=math.sin(2 * tau * w * t) * 0.18 * unit * a,
                 rot=math.cos(tau * w * t) * 8 * a)
    if name == "shake":
        return T(x=_noise(t * 25 * w, seed) * 0.04 * unit * a, y=_noise(t * 25 * w, seed + 7) * 0.04 * unit * a,
                 rot=_noise(t * 20 * w, seed + 11) * 2 * a)
    if name == "tremble":
        return T(x=_noise(t * 60 * w, seed) * 0.008 * unit * a, y=_noise(t * 60 * w, seed + 5) * 0.008 * unit * a)
    if name == "drift":
        return T(x=_noise(t * 0.3 * w, seed) * 0.15 * unit * a, y=_noise(t * 0.3 * w, seed + 9) * 0.1 * unit * a)
    if name in ("walk", "run"):
        f = 2.0 if name == "walk" else 3.2
        step = math.sin(tau * w * f * t)
        return T(y=-abs(step) * (0.04 if name == "walk" else 0.08) * unit * a,
                 rot=step * (2.5 if name == "walk" else 5) * a,
                 sy=1 - abs(math.cos(tau * w * f * t)) * 0.02 * a)
    if name == "flicker":
        return T(opacity=0.75 + 0.25 * (1 if _noise(t * 12 * w, seed) > -0.6 else 0.2))
    if name == "glitch":
        on = _noise(t * 8 * w, seed) > 0.55
        return T(x=(_noise(t * 90, seed + 2) * 0.06 * unit * a) if on else 0, sx=1 + (0.05 * a if on else 0))
    if name == "swing_in_wind" or name == "leaf":
        return T(rot=math.sin(tau * w * 0.6 * t) * 10 * a + _noise(t * 2 * w, seed) * 4 * a,
                 x=_noise(t * 0.8 * w, seed + 1) * 0.05 * unit * a)
    if name == "none" or not name:
        return T()
    raise ValueError(f"unknown motion preset '{name}'. Options: {', '.join(PRESETS)}")


PRESETS = ["float", "bob", "bounce", "jump", "sway", "pendulum", "wave", "nod", "headshake", "talk", "breathe",
           "idle", "pulse", "heartbeat", "wobble", "spin", "flip", "orbit", "figure8", "shake", "tremble",
           "drift", "walk", "run", "flicker", "glitch", "leaf"]


# ---------------------------------------------------------------- entrances / exits
def transition(name: str, p: float, unit: float, canvas: tuple[int, int], entering: bool, easing: str = "") -> T:
    """p: progress 0..1 of the in/out animation. For exits p goes 0 (visible) -> 1 (gone)."""
    if entering:
        e = ease(easing or ("back_out" if name in ("pop", "zoom") else "bounce_out" if name == "drop" else "cubic_out"), p)
        k = 1 - e  # 1 = fully away
    else:
        e = ease(easing or "cubic_in", p)
        k = e
    W, H = canvas
    if name == "fade":
        return T(opacity=1 - k)
    if name in ("slide_left", "slide_right", "slide_up", "slide_down"):
        dx = {"slide_left": -W, "slide_right": W}.get(name, 0)
        dy = {"slide_up": -H, "slide_down": H}.get(name, 0)
        # entering from the named side
        return T(x=dx * 0.6 * k, y=dy * 0.6 * k, opacity=min(1.0, 1 - k + 0.3))
    if name == "pop" or name == "zoom":
        s = max(0.001, 1 - k)
        return T(sx=s, sy=s, opacity=min(1.0, (1 - k) * 2))
    if name == "drop":
        return T(y=-H * 0.7 * k)
    if name == "rise":
        return T(y=H * 0.3 * k, opacity=1 - k)
    if name == "spin":
        s = max(0.001, 1 - k)
        return T(rot=360 * k, sx=s, sy=s, opacity=1 - k)
    if name == "blur" or name == "none":
        return T(opacity=1 - k)
    raise ValueError(f"unknown transition '{name}'. Options: {', '.join(TRANSITIONS)}")


TRANSITIONS = ["fade", "slide_left", "slide_right", "slide_up", "slide_down", "pop", "zoom", "drop", "rise", "spin", "none"]


# ---------------------------------------------------------------- keyframes & paths
KEY_PROPS = ("x", "y", "rot", "scale", "sx", "sy", "opacity", "depth")


def keyframe_value(keys: list[dict], t: float, prop: str, default: float) -> float:
    pts = [k for k in keys if prop in k]
    if not pts:
        return default
    pts.sort(key=lambda k: k["t"])
    if t <= pts[0]["t"]:
        return float(pts[0][prop])
    for a, b in zip(pts, pts[1:]):
        if a["t"] <= t <= b["t"]:
            span = max(b["t"] - a["t"], 1e-6)
            e = ease(b.get("ease", "ease_in_out"), (t - a["t"]) / span)
            return float(a[prop]) + (float(b[prop]) - float(a[prop])) * e
    return float(pts[-1][prop])


def catmull_rom(points: list[list[float]], u: float, closed: bool = False) -> tuple[float, float, float]:
    """Point and tangent angle (deg) on a smooth curve through points, u in 0..1."""
    n = len(points)
    if n == 1:
        return points[0][0], points[0][1], 0.0
    segs = n if closed else n - 1
    f = min(max(u, 0.0), 0.999999) * segs
    i = int(f)
    lt = f - i

    def P(j):
        if closed:
            return points[j % n]
        return points[min(max(j, 0), n - 1)]

    p0, p1, p2, p3 = P(i - 1), P(i), P(i + 1), P(i + 2)

    def cr(a, b, c, d, t):
        return 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)

    def dcr(a, b, c, d, t):
        return 0.5 * ((-a + c) + 2 * (2 * a - 5 * b + 4 * c - d) * t + 3 * (-a + 3 * b - 3 * c + d) * t * t)

    x = cr(p0[0], p1[0], p2[0], p3[0], lt)
    y = cr(p0[1], p1[1], p2[1], p3[1], lt)
    dx = dcr(p0[0], p1[0], p2[0], p3[0], lt)
    dy = dcr(p0[1], p1[1], p2[1], p3[1], lt)
    return x, y, math.degrees(math.atan2(dy, dx))
