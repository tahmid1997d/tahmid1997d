"""Shared helpers: output paths, ffmpeg calls, font lookup."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path


def output_dir() -> Path:
    d = Path(os.environ.get("MOTIONVOICE_OUTPUT", Path.home() / "motionvoice-output")).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    return d


def out_path(prefix: str, ext: str, name: str | None = None) -> Path:
    if name:
        p = Path(name).expanduser()
        if not p.is_absolute():
            p = output_dir() / p
        if not p.suffix:
            p = p.with_suffix("." + ext)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return output_dir() / f"{prefix}-{stamp}-{uuid.uuid4().hex[:5]}.{ext}"


def need_ffmpeg() -> str:
    exe = os.environ.get("FFMPEG", "ffmpeg")
    if not shutil.which(exe):
        raise RuntimeError("ffmpeg not found. Install it (winget install ffmpeg / brew install ffmpeg / apt install ffmpeg).")
    return exe


def run_ffmpeg(args: list[str]) -> None:
    cmd = [need_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + (r.stderr.strip()[-1500:] or "unknown error"))


def probe_duration(path: str | Path) -> float:
    exe = shutil.which("ffprobe")
    if exe:
        r = subprocess.run(
            [exe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True,
        )
        try:
            return float(r.stdout.strip())
        except ValueError:
            pass
    # fallback: decode to wav and count
    from .lipsync import load_pcm
    pcm, sr = load_pcm(path)
    return len(pcm) / sr


FONT_CANDIDATES = [
    # Bengali-capable first
    "NotoSansBengali-Regular.ttf", "NotoSansBengali-Bold.ttf", "NotoSerifBengali-Regular.ttf",
    "Hind Siliguri", "HindSiliguri-Regular.ttf", "SolaimanLipi.ttf", "Kalpurush.ttf",
    "Nirmala.ttf", "Nirmala.ttc", "NirmalaB.ttf", "Vrinda.ttf", "KohinoorBangla.ttc", "Bangla Sangam MN.ttc",
    # general
    "NotoSans-Regular.ttf", "DejaVuSans.ttf", "Arial.ttf", "arial.ttf", "Helvetica.ttc",
]
FONT_DIRS = [
    "/usr/share/fonts", "/usr/local/share/fonts", str(Path.home() / ".fonts"),
    str(Path.home() / ".local/share/fonts"), "/Library/Fonts", "/System/Library/Fonts",
    str(Path.home() / "Library/Fonts"), "C:/Windows/Fonts",
]


def find_font(preferred: str | None = None) -> str | None:
    if preferred and Path(preferred).expanduser().exists():
        return str(Path(preferred).expanduser())
    env = os.environ.get("MOTIONVOICE_FONT")
    if env and Path(env).exists():
        return env
    wanted = ([preferred] if preferred else []) + FONT_CANDIDATES
    files: dict[str, str] = {}
    for d in FONT_DIRS:
        if os.path.isdir(d):
            for root, _, names in os.walk(d):
                for n in names:
                    files.setdefault(n.lower(), os.path.join(root, n))
    for w in wanted:
        if not w:
            continue
        hit = files.get(w.lower())
        if hit:
            return hit
        for n, p in files.items():  # loose match e.g. "Hind Siliguri"
            if w.lower().replace(" ", "") in n.replace(" ", "") and n.endswith((".ttf", ".otf", ".ttc")):
                return p
    return None


# ---------------------------------------------------------------- cloud helpers
def public_base() -> str | None:
    """Base URL where this server is reachable (cloud mode), e.g. https://me-motionvoice.hf.space"""
    u = os.environ.get("PUBLIC_URL") or (f"https://{os.environ['SPACE_HOST']}" if os.environ.get("SPACE_HOST") else "")
    return u.rstrip("/") or None


def file_url(path: str | Path) -> str | None:
    base = public_base()
    if not base:
        return None
    try:
        rel = Path(path).resolve().relative_to(output_dir().resolve())
    except ValueError:
        return None
    tok = os.environ.get("MOTIONVOICE_TOKEN", "")
    prefix = f"/{tok}" if tok else ""
    from urllib.parse import quote
    return f"{base}{prefix}/files/{quote(rel.as_posix())}"


def resolve_input(v: str) -> str:
    """Accept local paths, http(s) URLs (downloaded once) or names of files in the output folder / uploads."""
    if not isinstance(v, str) or not v or v.startswith("#"):
        return v
    if v.startswith(("http://", "https://")):
        import hashlib
        import urllib.request
        from urllib.parse import unquote, urlparse
        # our own /files/ links -> local file
        if "/files/" in v and public_base() and v.startswith(public_base()):
            local = output_dir() / unquote(v.split("/files/", 1)[1])
            if local.exists():
                return str(local)
        name = Path(unquote(urlparse(v).path)).name or "download"
        dst = output_dir() / "inputs" / f"{hashlib.sha1(v.encode()).hexdigest()[:10]}_{name}"
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(v, headers={"User-Agent": "Mozilla/5.0 motion-voice-mcp"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dst, "wb") as f:
                shutil.copyfileobj(r, f)
        return str(dst)
    p = Path(v).expanduser()
    if p.exists():
        return str(p)
    for cand in (output_dir() / v, output_dir() / "uploads" / v):
        if cand.exists():
            return str(cand)
    return v
