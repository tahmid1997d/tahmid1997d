#!/usr/bin/env python3
"""Motion presets for any clip (Muse, phone, AI video). Every command: input -> output.

  push    smooth slow zoom in/out (Ken Burns)       motion.py push in.mp4 out.mp4 --zoom 1.2 --focus 0.5,0.4
  snap    snap zoom punch at a moment                motion.py snap in.mp4 out.mp4 --at 2.0 --zoom 1.35
  shake   camera shake / impact                      motion.py shake in.mp4 out.mp4 --at 1.5 --dur 0.4
  flash   white flash (zoom-through / beat hit)      motion.py flash in.mp4 out.mp4 --at 2.0
  ramp    speed ramp: smooth slow-mo section         motion.py ramp in.mp4 out.mp4 --at 2 --dur 1.2 --speed 0.4
  look    colour look preset                         motion.py look in.mp4 out.mp4 --style cinematic
  title   animated title (Bangla + English)          motion.py title in.mp4 out.mp4 --text "মিউ মিউ" --at 0.3 --dur 2.5
  join    join clips with transitions                motion.py join a.mp4 b.mp4 c.mp4 -o out.mp4 --trans zoomin --tdur 0.5
  smooth  make motion smoother (60fps interpolate)   motion.py smooth in.mp4 out.mp4 --fps 60

Run `motion.py <command> -h` for every option; `motion.py looks` / `motion.py transitions` list choices.
"""
import argparse, json, math, os, subprocess, sys, tempfile

ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg failed:\n" + r.stderr[-1500:])

def info(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                          "-of", "json", path], capture_output=True, text=True, check=True)
    j = json.loads(out.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    n, d = v["r_frame_rate"].split("/")
    return dict(w=v["width"], h=v["height"], fps=float(n) / float(d), dur=float(j["format"]["duration"]),
                audio=any(s["codec_type"] == "audio" for s in j["streams"]))

def audio_args(i):
    return ["-map", "0:a?", "-c:a", "aac", "-b:a", "192k"] if i["audio"] else []

def zoom_filter(i, zexpr, fx=0.5, fy=0.5):
    # scale per frame (eval=frame) then crop back to the original size -> smooth zoom without zoompan jitter
    W, H = i["w"], i["h"]
    return (f"scale=w='trunc(iw*({zexpr})/2)*2':h='trunc(ih*({zexpr})/2)*2':eval=frame:flags=bicubic,"
            f"crop={W}:{H}:x='(in_w-{W})*{fx}':y='(in_h-{H})*{fy}'")

def smoothstep(u): return f"(({u})*({u})*(3-2*({u})))"

# ---------------------------------------------------------------- commands
def cmd_push(a):
    i = info(a.input); D = i["dur"]
    u = f"clip(t/{D},0,1)"
    z = f"1+({a.zoom}-1)*{smoothstep(u)}" if a.dir == "in" else f"{a.zoom}-({a.zoom}-1)*{smoothstep(u)}"
    fx, fy = map(float, a.focus.split(","))
    run(["ffmpeg", "-y", "-i", a.input, "-vf", zoom_filter(i, z, fx, fy), "-map", "0:v"] + audio_args(i) + ENC + [a.output])

def cmd_snap(a):
    i = info(a.input); A, R, Hd, B = a.at, a.rise, a.hold, a.back
    e = (f"if(lt(t,{A}),0,if(lt(t,{A + R}),{smoothstep(f'(t-{A})/{R}')},"
         f"if(lt(t,{A + R + Hd}),1,max(0,1-{smoothstep(f'clip((t-{A + R + Hd})/{B},0,1)')}))))")
    if a.back <= 0:  # stay zoomed
        e = f"if(lt(t,{A}),0,if(lt(t,{A + R}),{smoothstep(f'(t-{A})/{R}')},1))"
    fx, fy = map(float, a.focus.split(","))
    run(["ffmpeg", "-y", "-i", a.input, "-vf", zoom_filter(i, f"1+({a.zoom}-1)*{e}", fx, fy), "-map", "0:v"] + audio_args(i) + ENC + [a.output])

def cmd_shake(a):
    i = info(a.input); W, H = i["w"], i["h"]; A, D, M = a.at, a.dur, a.amount
    env = f"between(t,{A},{A + D})*(1-(t-{A})/{D})"
    vf = (f"scale=trunc(iw*1.08/2)*2:trunc(ih*1.08/2)*2,"
          f"crop={W}:{H}:x='(in_w-{W})/2+{M}*sin(t*71)*{env}':y='(in_h-{H})/2+{M}*cos(t*53)*{env}'")
    run(["ffmpeg", "-y", "-i", a.input, "-vf", vf, "-map", "0:v"] + audio_args(i) + ENC + [a.output])

def cmd_flash(a):
    i = info(a.input)
    vf = f"eq=brightness='{a.strength}*exp(-abs(t-{a.at})*{1 / max(a.dur, 0.02)})':eval=frame"
    run(["ffmpeg", "-y", "-i", a.input, "-vf", vf, "-map", "0:v"] + audio_args(i) + ENC + [a.output])

def atempo_chain(speed):
    parts, s = [], speed
    while s < 0.5: parts.append("atempo=0.5"); s /= 0.5
    while s > 2.0: parts.append("atempo=2.0"); s /= 2.0
    parts.append(f"atempo={s:.4f}"); return ",".join(parts)

def cmd_ramp(a):
    i = info(a.input); A, D, S = a.at, a.dur, a.speed; fps = round(i["fps"])
    v = (f"[0:v]split=3[v1][v2][v3];"
         f"[v1]trim=0:{A},setpts=PTS-STARTPTS,fps={fps}[a1];"
         f"[v2]trim={A}:{A + D},setpts=(PTS-STARTPTS)/{S},minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1[a2];"
         f"[v3]trim=start={A + D},setpts=PTS-STARTPTS,fps={fps}[a3];")
    if i["audio"]:
        v += (f"[0:a]asplit=3[x1][x2][x3];[x1]atrim=0:{A},asetpts=PTS-STARTPTS[b1];"
              f"[x2]atrim={A}:{A + D},asetpts=PTS-STARTPTS,{atempo_chain(S)}[b2];"
              f"[x3]atrim=start={A + D},asetpts=PTS-STARTPTS[b3];"
              f"[a1][b1][a2][b2][a3][b3]concat=n=3:v=1:a=1[v][a]")
        maps = ["-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    else:
        v += "[a1][a2][a3]concat=n=3:v=1:a=0[v]"; maps = ["-map", "[v]"]
    run(["ffmpeg", "-y", "-i", a.input, "-filter_complex", v] + maps + ENC + [a.output])

LOOKS = {
    "vivid":     "eq=saturation=1.35:contrast=1.08",
    "warm":      "colorbalance=rs=.08:gs=.02:bs=-.08:rm=.05:bm=-.05,eq=saturation=1.1",
    "cool":      "colorbalance=rs=-.06:bs=.08:rm=-.04:bm=.06,eq=saturation=1.05",
    "cinematic": "curves=preset=medium_contrast,colorbalance=rs=-.05:bs=.08:rh=.08:bh=-.06,eq=saturation=0.92,vignette=PI/5",
    "cartoon":   "eq=saturation=1.5:contrast=1.12,unsharp=7:7:1.2",
    "dreamy":    "format=gbrp,split[a][b];[b]gblur=sigma=14[bb];[a][bb]blend=all_mode=screen:all_opacity=0.35,eq=saturation=1.1",
    "vintage":   "curves=preset=vintage,vignette=PI/4",
    "bw":        "hue=s=0,eq=contrast=1.15",
    "kids":      "eq=saturation=1.4:brightness=0.03:contrast=1.06,unsharp=5:5:0.8",
}

def cmd_look(a):
    i = info(a.input)
    run(["ffmpeg", "-y", "-i", a.input, "-filter_complex", f"[0:v]{LOOKS[a.style]},format=yuv420p[v]", "-map", "[v]"] + audio_args(i) + ENC + [a.output])

def cmd_title(a):
    from PIL import Image, ImageDraw, ImageFont
    i = info(a.input); W, H = i["w"], i["h"]
    bangla = any("ঀ" <= ch <= "৿" for ch in a.text)
    font = a.font or ("/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf" if bangla else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    size = int(a.size * H / 1080)
    f = ImageFont.truetype(font, size)
    tmp = tempfile.mkdtemp()
    png = os.path.join(tmp, "title.png")
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    lines = a.text.split("\\n")
    lh = int(size * 1.35); total = lh * len(lines)
    y0 = {"top": int(H * 0.12), "center": (H - total) // 2, "bottom": int(H * 0.80) - total}[a.pos]
    for k, line in enumerate(lines):
        y = y0 + k * lh + lh // 2
        if a.box:
            bb = d.textbbox((W / 2, y), line, font=f, anchor="mm", stroke_width=int(size * 0.08))
            d.rounded_rectangle([bb[0] - size * 0.4, bb[1] - size * 0.2, bb[2] + size * 0.4, bb[3] + size * 0.2], radius=size // 2, fill=(0, 0, 0, 120))
        d.text((W / 2, y), line, font=f, fill=a.color, stroke_width=int(size * 0.08), stroke_fill=a.stroke, anchor="mm")
    img.save(png)
    A, D, T = a.at, a.dur, 0.35
    alpha = f"if(lt(T,{A}),0,if(lt(T,{A + T}),(T-{A})/{T},if(lt(T,{A + D - T}),1,max(0,({A + D}-T)/{T}))))"
    rise = f"if(lt(t,{A}),{int(size*0.6)},{int(size*0.6)}*pow(max(0,1-(t-{A})/{T}),3))"
    fc = (f"[1:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*({alpha})'[t];"
          f"[0:v][t]overlay=x=0:y='{rise}':eval=frame,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-i", a.input, "-loop", "1", "-i", png, "-filter_complex", fc, "-map", "[v]", "-shortest"]
        + audio_args(i) + ENC + [a.output])

TRANS = ["fade", "dissolve", "zoomin", "smoothleft", "smoothright", "smoothup", "slideleft", "circleopen", "circleclose",
         "radial", "pixelize", "wipeleft", "fadewhite", "fadeblack", "hblur", "squeezeh", "diagtl", "horzopen"]

def cmd_join(a):
    clips = a.inputs; infos = [info(c) for c in clips]
    W, H = (infos[0]["w"], infos[0]["h"]) if not a.size else map(int, a.size.split("x"))
    fps = a.fps; T = a.tdur
    args = ["ffmpeg", "-y"]
    for c in clips: args += ["-i", c]
    n = len(clips); extra = 0; fc = []
    for k, c in enumerate(clips):
        fc.append(f"[{k}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v{k}]")
        if infos[k]["audio"]:
            fc.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{k}]")
        else:
            args += ["-f", "lavfi", "-t", str(infos[k]["dur"]), "-i", "anullsrc=r=48000:cl=stereo"]
            fc.append(f"[{n + extra}:a]asetpts=PTS-STARTPTS[a{k}]"); extra += 1
    prev_v, prev_a, offset = "v0", "a0", 0.0
    for k in range(1, n):
        offset += infos[k - 1]["dur"] - T
        tr = a.trans if a.trans != "mix" else TRANS[(k * 3) % len(TRANS)]
        fc.append(f"[{prev_v}][v{k}]xfade=transition={tr}:duration={T}:offset={offset:.3f}[vx{k}]")
        fc.append(f"[{prev_a}][a{k}]acrossfade=d={T}[ax{k}]")
        prev_v, prev_a = f"vx{k}", f"ax{k}"
    args += ["-filter_complex", ";".join(fc), "-map", f"[{prev_v}]", "-map", f"[{prev_a}]", "-c:a", "aac", "-b:a", "192k"] + ENC + [a.output]
    run(args)

def cmd_smooth(a):
    i = info(a.input)
    vf = f"minterpolate=fps={a.fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    run(["ffmpeg", "-y", "-i", a.input, "-vf", vf, "-map", "0:v"] + audio_args(i) + ENC + [a.output])

# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    def io(p): p.add_argument("input"); p.add_argument("output")
    p = sp.add_parser("push"); io(p); p.add_argument("--zoom", type=float, default=1.15); p.add_argument("--dir", choices=["in", "out"], default="in")
    p.add_argument("--focus", default="0.5,0.5", help="x,y 0..1 where to zoom (0.5,0.5 = centre)"); p.set_defaults(f=cmd_push)
    p = sp.add_parser("snap"); io(p); p.add_argument("--at", type=float, required=True); p.add_argument("--zoom", type=float, default=1.35)
    p.add_argument("--rise", type=float, default=0.12); p.add_argument("--hold", type=float, default=0.6); p.add_argument("--back", type=float, default=0.3, help="0 = stay zoomed")
    p.add_argument("--focus", default="0.5,0.5"); p.set_defaults(f=cmd_snap)
    p = sp.add_parser("shake"); io(p); p.add_argument("--at", type=float, required=True); p.add_argument("--dur", type=float, default=0.4)
    p.add_argument("--amount", type=float, default=14); p.set_defaults(f=cmd_shake)
    p = sp.add_parser("flash"); io(p); p.add_argument("--at", type=float, required=True); p.add_argument("--dur", type=float, default=0.12)
    p.add_argument("--strength", type=float, default=0.8); p.set_defaults(f=cmd_flash)
    p = sp.add_parser("ramp"); io(p); p.add_argument("--at", type=float, required=True); p.add_argument("--dur", type=float, default=1.0)
    p.add_argument("--speed", type=float, default=0.4, help="0.25-0.8 slow motion, >1 speed up"); p.set_defaults(f=cmd_ramp)
    p = sp.add_parser("look"); io(p); p.add_argument("--style", choices=list(LOOKS), default="vivid"); p.set_defaults(f=cmd_look)
    p = sp.add_parser("title"); io(p); p.add_argument("--text", required=True, help="use \\n for a new line"); p.add_argument("--at", type=float, default=0.3)
    p.add_argument("--dur", type=float, default=2.5); p.add_argument("--pos", choices=["top", "center", "bottom"], default="center")
    p.add_argument("--size", type=int, default=96, help="font size at 1080p"); p.add_argument("--color", default="#FFD43B")
    p.add_argument("--stroke", default="#3A1450"); p.add_argument("--box", action="store_true"); p.add_argument("--font", default=None); p.set_defaults(f=cmd_title)
    p = sp.add_parser("join"); p.add_argument("inputs", nargs="+"); p.add_argument("-o", "--output", required=True)
    p.add_argument("--trans", default="fade", choices=TRANS + ["mix"]); p.add_argument("--tdur", type=float, default=0.5)
    p.add_argument("--fps", type=int, default=30); p.add_argument("--size", default=None, help="WxH, default = first clip"); p.set_defaults(f=cmd_join)
    p = sp.add_parser("smooth"); io(p); p.add_argument("--fps", type=int, default=60); p.set_defaults(f=cmd_smooth)
    sp.add_parser("looks").set_defaults(f=lambda a: print("\n".join(LOOKS)))
    sp.add_parser("transitions").set_defaults(f=lambda a: print("\n".join(TRANS + ["mix  (a different one each cut)"])))
    a = ap.parse_args(); a.f(a)
    if hasattr(a, "output") and a.output: print("saved", a.output)

if __name__ == "__main__":
    main()
