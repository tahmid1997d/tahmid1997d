"""Finishing: mux voice + music, burn subtitles, join clips with transitions, export for platforms."""
from __future__ import annotations

from pathlib import Path

from .render import caption_image, parse_srt
from .util import out_path, probe_duration, run_ffmpeg

PLATFORMS = {
    "reels": (1080, 1920), "instagram_reels": (1080, 1920), "facebook_reels": (1080, 1920), "tiktok": (1080, 1920),
    "shorts": (1080, 1920), "story": (1080, 1920), "feed_square": (1080, 1080), "feed_portrait": (1080, 1350),
    "youtube": (1920, 1080), "landscape": (1920, 1080), "meta_ai": (1080, 1920),
}


def _video_size(path: str) -> tuple[int, int]:
    import json
    import shutil
    import subprocess
    r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "json", path], capture_output=True, text=True)
    st = json.loads(r.stdout)["streams"][0]
    return int(st["width"]), int(st["height"])


def _has_audio(path: str) -> bool:
    import shutil
    import subprocess
    exe = shutil.which("ffprobe")
    if not exe:
        return True
    r = subprocess.run([exe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def compose(video: str, voice: str | None = None, music: str | None = None, music_volume: float = 0.18,
            duck: bool = True, subtitles: str | None = None, subtitle_style: dict | None = None,
            platform: str | None = None, fit: str = "cover", keep_original_audio: bool = True,
            output: str | None = None) -> dict:
    v = str(Path(video).expanduser())
    dur = probe_duration(v)
    inputs = ["-i", v]
    fc: list[str] = []
    vlabel = "0:v"
    if platform:
        if platform not in PLATFORMS:
            raise ValueError(f"platform must be one of {', '.join(PLATFORMS)}")
        W, H = PLATFORMS[platform]
        if fit == "cover":
            fc.append(f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[v0]")
        else:  # contain with blurred background
            fc.append(f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:5[bg];"
                      f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v0]")
        vlabel = "v0"
    else:
        W, H = _video_size(v)
    idx = 1
    if subtitles:
        cues = parse_srt(subtitles)
        style = subtitle_style or {}
        y = float(style.get("y", 0.8))
        for i, (a, b, text) in enumerate(cues):
            png = out_path(f"cap{i}", "png")
            caption_image(text, W, H, style).save(png)
            inputs += ["-i", str(png)]
            fc.append(f"[{vlabel}][{idx}:v]overlay=x=(W-w)/2:y={y}*H-h/2:enable='between(t,{a:.3f},{b:.3f})'[c{i}]")
            vlabel = f"c{i}"
            idx += 1
    audio_parts = []
    if keep_original_audio and _has_audio(v):
        audio_parts.append("0:a")
    if voice:
        inputs += ["-i", str(Path(voice).expanduser())]
        audio_parts.append(f"{idx}:a")
        voice_label = f"{idx}:a"
        idx += 1
    else:
        voice_label = None
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(Path(music).expanduser())]
        fc.append(f"[{idx}:a]volume={music_volume},afade=t=out:st={max(dur - 1.5, 0)}:d=1.5[mus]")
        if duck and voice_label:
            fc.append(f"[{voice_label}]asplit[vo][sc]")
            fc.append("[mus][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[musd]")
            audio_parts = [p if p != voice_label else "vo" for p in audio_parts]
            audio_parts.append("musd")
        else:
            audio_parts.append("mus")
        idx += 1
    alabel = None
    if len(audio_parts) == 1 and not audio_parts[0].startswith(("vo", "mus")) and ":" in audio_parts[0]:
        alabel = audio_parts[0]
    elif audio_parts:
        fc.append("".join(f"[{p}]" for p in audio_parts) + f"amix=inputs={len(audio_parts)}:normalize=0:duration=first[aout]")
        alabel = "aout"
    dst = out_path("final", "mp4", output)
    args = [*inputs]
    if fc:
        args += ["-filter_complex", ";".join(fc)]
    args += ["-map", f"[{vlabel}]" if vlabel not in ("0:v",) else "0:v"]
    if alabel:
        args += ["-map", f"[{alabel}]" if alabel == "aout" else alabel, "-c:a", "aac", "-b:a", "192k"]
    args += ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             "-t", f"{dur:.3f}", str(dst)]
    run_ffmpeg(args)
    return {"video": str(dst), "duration": round(probe_duration(dst), 3)}


XFADES = ["fade", "fadeblack", "fadewhite", "wipeleft", "wiperight", "slideleft", "slideright", "slideup", "slidedown",
          "circleopen", "circleclose", "dissolve", "pixelize", "radial", "smoothleft", "smoothright", "zoomin",
          "hblur", "squeezev", "squeezeh", "cut"]


def concat(clips: list[str], transition: str = "fade", transition_duration: float = 0.5, output: str | None = None,
           width: int | None = None, height: int | None = None, fps: int = 30) -> dict:
    if len(clips) < 2:
        raise ValueError("need at least two clips")
    if transition not in XFADES:
        raise ValueError(f"transition must be one of {', '.join(XFADES)}")
    paths = [str(Path(c).expanduser()) for c in clips]
    durs = [probe_duration(p) for p in paths]
    if not width or not height:
        import json
        import shutil
        import subprocess
        r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "json", paths[0]], capture_output=True, text=True)
        st = json.loads(r.stdout)["streams"][0]
        width, height = width or st["width"], height or st["height"]
    td = 0.0 if transition == "cut" else transition_duration
    inputs, fc = [], []
    for i, p in enumerate(paths):
        inputs += ["-i", p]
        fc.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},setsar=1,format=yuv420p[v{i}]")
        if _has_audio(p):
            fc.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}]")
        else:
            fc.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{durs[i]}[a{i}]")
    vprev, aprev, off = "v0", "a0", durs[0]
    for i in range(1, len(paths)):
        off_i = off - td
        if td > 0:
            fc.append(f"[{vprev}][v{i}]xfade=transition={transition}:duration={td}:offset={off_i:.3f}[vx{i}]")
            fc.append(f"[{aprev}][a{i}]acrossfade=d={td}[ax{i}]")
        else:
            fc.append(f"[{vprev}][{aprev}][v{i}][a{i}]concat=n=2:v=1:a=1[vx{i}][ax{i}]")
        vprev, aprev = f"vx{i}", f"ax{i}"
        off = off_i + durs[i]
    dst = out_path("joined", "mp4", output)
    run_ffmpeg([*inputs, "-filter_complex", ";".join(fc), "-map", f"[{vprev}]", "-map", f"[{aprev}]",
                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", str(dst)])
    return {"video": str(dst), "duration": round(probe_duration(dst), 3)}
