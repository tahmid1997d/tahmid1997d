#!/usr/bin/env python3
"""Resolution presets: export one clip to every platform size in one command.

Examples
  python3 export.py clip.mp4 reels youtube square
  python3 export.py clip.mp4 all --fit blur --smooth --enhance
  python3 export.py clip.mp4 youtube4k --fit crop --out exports/
  python3 export.py --list
"""
import argparse, json, os, subprocess, sys

PRESETS = {
    #  name        w     h     fps  max video bitrate   note
    "reels":     (1080, 1920, 30, "12M", "Instagram/Facebook Reels 9:16"),
    "shorts":    (1080, 1920, 30, "12M", "YouTube Shorts 9:16"),
    "tiktok":    (1080, 1920, 30, "10M", "TikTok 9:16"),
    "story":     (1080, 1920, 30, "8M",  "Instagram/WhatsApp Story 9:16"),
    "feed45":    (1080, 1350, 30, "8M",  "Instagram/Facebook feed 4:5"),
    "square":    (1080, 1080, 30, "8M",  "Square 1:1"),
    "youtube":   (1920, 1080, 30, "16M", "YouTube 1080p 16:9"),
    "youtube60": (1920, 1080, 60, "24M", "YouTube 1080p 60fps (smooth motion)"),
    "youtube4k": (3840, 2160, 30, "45M", "YouTube 4K 16:9"),
    "whatsapp":  (720, 1280, 30, "3M",   "Small file for WhatsApp/Messenger 9:16"),
}

def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", path], capture_output=True, text=True, check=True)
    s = json.loads(out.stdout)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return s["width"], s["height"], float(num) / float(den)

def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
                         capture_output=True, text=True)
    return bool(out.stdout.strip())

def build_filter(w, h, fps, fit, smooth, enhance, src_fps):
    up = "flags=lanczos"
    if fit == "crop":      # fill the frame, cut the edges
        chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase:{up},crop={w}:{h}[v0]"
    elif fit == "pad":     # whole video, black bars
        chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease:{up},pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black[v0]"
    else:                  # blur: whole video on a blurred, zoomed copy of itself (looks native on 9:16)
        chain = (f"[0:v]split[a][b];"
                 f"[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=40:2,eq=brightness=-0.05[bg];"
                 f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease:{up}[fg];"
                 f"[bg][fg]overlay=(W-w)/2:(H-h)/2[v0]")
    post = []
    if enhance:
        post.append("hqdn3d=1.5:1.5:6:6,unsharp=5:5:0.6:5:5:0.0,eq=contrast=1.05:saturation=1.12")
    if smooth and fps > src_fps + 1:
        # motion-interpolated frames: real in-between frames instead of duplicated ones
        post.append(f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1")
    else:
        post.append(f"fps={fps}")
    post.append("format=yuv420p")
    return chain + ";[v0]" + ",".join(post) + "[v]"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?")
    ap.add_argument("presets", nargs="*", help="preset names, or 'all'")
    ap.add_argument("--fit", choices=["blur", "crop", "pad"], default="blur", help="how to handle a different shape (default: blur)")
    ap.add_argument("--smooth", action="store_true", help="motion-interpolate up to the preset fps (slow, very smooth)")
    ap.add_argument("--enhance", action="store_true", help="light denoise + sharpen + colour pop")
    ap.add_argument("--out", default=None, help="output folder (default: next to the input)")
    ap.add_argument("--list", action="store_true", help="show presets")
    a = ap.parse_args()
    if a.list or not a.input:
        for k, (w, h, f, br, note) in PRESETS.items():
            print(f"{k:10s} {w}x{h} @{f}fps  max {br:>4s}  {note}")
        return
    names = list(PRESETS) if (not a.presets or a.presets == ["all"]) else a.presets
    bad = [n for n in names if n not in PRESETS]
    if bad: sys.exit(f"unknown preset(s): {bad}. Use --list.")
    sw, sh, sfps = probe(a.input)
    audio = has_audio(a.input)
    outdir = a.out or os.path.dirname(os.path.abspath(a.input))
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(a.input))[0]
    for n in names:
        w, h, fps, br, note = PRESETS[n]
        out = os.path.join(outdir, f"{base}_{n}_{w}x{h}.mp4")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", a.input, "-filter_complex",
               build_filter(w, h, fps, a.fit, a.smooth, a.enhance, sfps), "-map", "[v]"]
        if audio: cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        cmd += ["-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "18",
                "-maxrate", br, "-bufsize", f"{int(br[:-1]) * 2}M", "-g", str(fps * 2),
                "-movflags", "+faststart", out]
        print(f"-> {n:10s} {w}x{h}@{fps} ({note})", flush=True)
        subprocess.run(cmd, check=True)
        print(f"   {out}")

if __name__ == "__main__":
    main()
