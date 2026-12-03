"""MCP server entry point. Works with any MCP client (Claude, ChatGPT, Cursor, Gemini CLI, VS Code, LM Studio...).

Run:
  motion-voice-mcp                       # stdio (desktop clients)
  motion-voice-mcp --http --port 8765    # streamable HTTP at http://127.0.0.1:8765/mcp
"""
from __future__ import annotations

import argparse
import json
import os
from typing import Any

try:  # mcp >= 2
    from mcp.server.mcpserver import Image, MCPServer as _Server
    _V2 = True
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server, Image  # type: ignore
    _V2 = False

from . import compose as C
from . import lipsync as L
from . import motion as MO
from . import photo25d as P
from . import prompts as PR
from . import render as R
from . import voice as V
from .util import file_url, output_dir, resolve_input

INSTRUCTIONS = """Motion & Voice studio: free TTS (Bangla + 70 languages), voice effects, lip-sync, 2D and 2.5D
animation, camera moves and video finishing. All files are written to the output folder; tools return paths.
Typical flows:
- Talking character: talking_character(image, text) -> MP4. Use preview_scene / the returned preview to check the
  mouth position, then adjust mouth={x,y,width}.
- Full animation: text_to_speech / dialogue_to_speech -> build a scene (call list_presets for the schema) ->
  preview_scene -> render_scene -> compose_video (music, subtitles, platform size).
- Photo to 2.5D: photo_to_25d(image, move='dolly_in').
- Prompts for Meta AI / other video AIs: motion_prompt, character_sheet_prompt, storyboard.
Positions in scenes are fractions of the canvas (0..1). Depth: 1 = subject plane, bigger = farther."""

if _V2:
    mcp = _Server(name="motion-voice", instructions=INSTRUCTIONS)
else:
    mcp = _Server("motion-voice", instructions=INSTRUCTIONS)


INPUT_ARGS = {"audio", "image", "video", "voice", "music", "subtitles", "depth", "clips", "scene", "background"}


def _resolve_arg(k, v):
    if k not in INPUT_ARGS:
        return v
    if k == "depth" and v in ("auto", "subject"):
        return v
    if isinstance(v, list):
        return [resolve_input(x) if isinstance(x, str) else x for x in v]
    if isinstance(v, str) and not v.lstrip().startswith("{"):
        return resolve_input(v)
    return v


def _add_urls(obj):
    """In cloud mode, add a download URL next to every output file path."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            out[k] = _add_urls(v)
            if isinstance(v, str) and v.startswith("/") and os.path.isfile(v):
                u = file_url(v)
                if u:
                    out[f"{k}_url"] = u
        return out
    if isinstance(obj, list):
        return [_add_urls(x) for x in obj]
    return obj


def tool(**kw):
    """mcp.tool() + resolve URL / uploaded-file inputs + add download URLs to results."""
    import functools

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            kwargs = {k: _resolve_arg(k, v) for k, v in kwargs.items()}
            return _add_urls(fn(*args, **kwargs))
        return mcp.tool(**kw)(wrapper)
    return deco


def _preview_image(path: str) -> Image:
    return Image(path=path)


# ======================================================================= voice
@tool()
def list_voices(provider: str = "edge", language: str = "bn") -> list[dict]:
    """List voices. provider: edge (free, online, 400+ voices), gemini (expressive, needs GEMINI_API_KEY),
    piper (offline). language filters edge voices by locale prefix e.g. 'bn', 'en-US', 'hi', 'ar' ('' = all)."""
    return V.list_voices(provider, language)


@tool()
def text_to_speech(text: str, provider: str = "edge", voice: str = "", style: str = "", rate: float = 1.0,
                   pitch_hz: int = 0, effect: str = "none", pitch_semitones: float = 0.0, output: str = "",
                   format: str = "mp3") -> dict:
    """Generate speech + word timings + .srt subtitles.

    provider: 'edge' (default, free; Bangla voices bn-BD-NabanitaNeural (female), bn-BD-PradeepNeural (male),
      bn-IN-TanishaaNeural, bn-IN-BashkarNeural), 'gemini' (style directions like style='say it cheerfully,
      like a kids cartoon narrator'; voices Kore, Puck, Zephyr, Fenrir...), 'piper' (offline .onnx voice).
    rate: 0.5-2.0 speed. pitch_hz: edge pitch shift (-50..50). effect: character preset (cartoon, chipmunk,
    child, deep, giant, monster, old, robot, alien, radio, phone, echo, cave, hall, ghost, narrator).
    pitch_semitones: extra pitch shift. format: mp3 | wav."""
    return V.synthesize(text, provider, voice, style, rate, pitch_hz, 1.0, effect, pitch_semitones, output or None, format)


@tool()
def voice_effect(audio: str, effect: str = "cartoon", pitch_semitones: float = 0.0, speed: float = 1.0,
                 extra_ffmpeg_filters: str = "", output: str = "") -> dict:
    """Apply a character voice effect / pitch / speed to any audio file (also your own recorded voice)."""
    p = V.apply_effect(audio, effect, pitch_semitones, speed, extra_ffmpeg_filters, output or None)
    return {"audio": str(p)}


@tool()
def dialogue_to_speech(lines: list[dict], gap: float = 0.35, output: str = "") -> dict:
    """Multi-character script -> one audio track + timeline (who speaks when) + subtitles.

    lines: [{"speaker": "Rina", "text": "...", "voice": "bn-BD-NabanitaNeural", "provider": "edge",
             "effect": "child", "rate": 1.0, "pitch_semitones": 0, "style": "", "pause_after": 0.4}, ...]
    Use the returned timeline_json as scene.timeline and give each character layer "speaker" + "talk_audio"
    (the returned audio) so only the speaking character moves its mouth."""
    return V.dialogue(lines, gap, output or None)


@tool()
def lipsync_from_audio(audio: str, fps: int = 24, sensitivity: float = 1.0, output: str = "") -> dict:
    """Analyse speech audio -> mouth-shape cues JSON (Rhubarb-compatible letters A-G,X plus per-frame shapes).
    Works for any language. Use it in scenes (layer.lipsync) or in other tools (After Effects, Blender, Moho)."""
    return L.save(audio, fps, sensitivity, output or None)


# ======================================================================= animation
@tool()
def list_presets() -> dict:
    """All motion presets, camera moves, transitions, voice effects, particles, styles and the scene schema."""
    return {
        "motion_presets": MO.PRESETS, "enter_exit": MO.TRANSITIONS, "easings": list(MO.EASINGS),
        "camera_presets": R.CAMERA_PRESETS, "photo_25d_moves": P.MOVES, "voice_effects": list(V.EFFECTS),
        "particles": ["snow", "rain", "sparkle", "stars", "fireflies", "dust", "bubbles", "embers", "confetti",
                      "petals", "leaves"],
        "clip_transitions": C.XFADES, "platforms": C.PLATFORMS, "prompt_styles": list(PR.STYLES),
        "output_dir": str(output_dir()),
        "scene_schema": SCENE_DOC,
    }


SCENE_DOC = """{
 "width":1080,"height":1920,"fps":30,"duration":"auto" (=audio length) or seconds,
 "background":"#112233" | "bg.jpg" | {"gradient":["#ff9a9e","#fad0c4"],"angle":90},
 "audio":"voice.mp3", "subtitles":"voice.srt", "subtitle_style":{"font":"Hind Siliguri","size":0.04,"color":"#fff"},
 "timeline":"dialogue.timeline.json",
 "camera":{"preset":"dolly_in|pan_left|orbit|handheld|vertigo|...","amount":1,"shake":0,
           "keys":[{"t":0,"x":0,"y":0,"zoom":1,"dolly":0,"rot":0},{"t":5,"dolly":0.3,"ease":"sine_in_out"}],
           "focus":1.0,"aperture":6},
 "post":{"vignette":0.4,"grain":0.03,"tint":"#ffaa66","tint_amount":0.1,"letterbox":0.12},
 "transparent":false,
 "layers":[
  {"id":"sky","src":"sky.png","x":0.5,"y":0.5,"width":1.3,"depth":6},
  {"id":"hills","src":"hills.png","x":0.5,"y":0.8,"width":1.2,"depth":3,"motion":"drift"},
  {"type":"particles","kind":"fireflies","count":60,"depth_range":[0.8,4],"z":2.5},
  {"id":"hero","src":"hero.png","x":0.5,"y":0.92,"height":0.55,"anchor":[0.5,1],"depth":1,
   "motion":[{"preset":"idle"},{"preset":"bounce","start":3,"end":4}],
   "enter":{"type":"drop","duration":0.8},"exit":"fade","shadow":true,
   "talk_audio":"voice.mp3","talk_motion":true,
   "mouth":{"x":0.5,"y":0.31,"width":0.08,"color":"#5a1414","cover":"#f2c39b"},
   "mouths":{"rest":"m_rest.png","open":"m_open.png"},"mouth_pos":[0.5,0.31],"mouth_width":0.1,
   "blink":{"eyes":[{"x":0.44,"y":0.24,"r":0.025},{"x":0.56,"y":0.24,"r":0.025}],"color":"#f2c39b"} | {"image":"eyes_closed.png"},
   "speaker":"Rina"},
  {"id":"arm","parent":"hero","src":"arm.png","x":0.7,"y":0.45,"anchor":[0.1,0.1],"width":0.3,"motion":"wave"},
  {"id":"bird","src":"bird.png","width":0.12,"depth":2,"motion":"flap?->use 'wave' or 'bob'",
   "path":{"points":[[-0.1,0.3],[0.5,0.2],[1.1,0.35]],"duration":6,"orient":false,"face_direction":true,"loop":true}},
  {"type":"text","text":"নতুন গল্প","font":"Hind Siliguri","size":0.06,"color":"#fff","stroke":6,
   "x":0.5,"y":0.12,"enter":"pop","reveal":{"type":"words","rate":3},"fixed":true},
  {"type":"shape","shape":"circle|rect|star|triangle|line","w":0.2,"h":0.1,"fill":"#ffcc00","gradient":["#f00","#ff0"]}
 ]
}
Layer keys: x,y (0..1 canvas, or 0..1 of parent for children), width/height (fraction) or scale, anchor [ax,ay],
rot, opacity, depth (2.5D: 1 subject plane, >1 farther), z (draw order override), start/end (seconds),
keys [{t,x,y,rot,scale,opacity,depth,ease}], motion (preset or list), enter/exit, path, parent, mirror, blur,
shadow, fixed (ignore camera), blend:'add'. Motion item: {preset, amount, speed, phase, start, end, when:'talking'}."""


@tool()
def render_scene(scene: dict | str, output: str = "", format: str = "mp4", subtitles: str = "",
                 quality: str = "high", start: float = 0.0, end: float | None = None) -> dict:
    """Render a 2D / 2.5D scene (dict or path to scene .json) to mp4 | webm | mov (alpha) | gif | png frames.
    Call list_presets for the schema. quality: draft | medium | high. Use start/end to render a section."""
    return R.render(scene, output or None, format, subtitles or None, quality, start, end)


@tool(structured_output=False)
def preview_scene(scene: dict | str, times: list[float] | None = None):
    """Render still frames (default: start, middle, end) so you can check layout before a full render.
    Returns the image(s) so you can see them."""
    paths = R.preview(scene, times)
    sheet = R.contact_sheet(paths) if len(paths) > 1 else paths[0]
    return [json.dumps(_add_urls({"frames": paths, "sheet": sheet})), _preview_image(sheet)]


@tool()
def talking_character(image: str, text: str = "", audio: str = "", provider: str = "edge", voice: str = "",
                      style: str = "", effect: str = "none", rate: float = 1.0,
                      mouth: dict | None = None, mouths: dict | None = None, eyes: list[dict] | None = None,
                      skin_color: str = "", background: str | dict = "", motion: str = "idle",
                      camera: str = "dolly_in", width: int = 1080, height: int = 1920, character_height: float = 0.6,
                      character_y: float = 0.95, subtitles: bool = True, particles: str = "",
                      title: str = "", font: str = "", output: str = "") -> dict:
    """One-shot talking 2D character video: voice (from text or your audio) + lip-sync + blinking + idle body
    motion + camera move + subtitles.

    image: character PNG (transparent best). mouth: {"x":0.5,"y":0.62,"width":0.12} as fractions of the
    image - where the mouth is; add "cover":"#skin" to paint over a drawn mouth. mouths: optional custom mouth
    images {"rest":..,"open":..,"wide":..,"round":..}. eyes: [{"x":..,"y":..,"r":0.03}] for blinking.
    background: '#hex', image path or {"gradient":[..]}. camera: see list_presets. particles: snow, sparkle...
    Check the returned preview image, then fix mouth/eyes positions and run again if needed."""
    if not text and not audio:
        raise ValueError("give text (to speak) or audio (your own voice file)")
    srt = None
    if text:
        v = V.synthesize(text, provider, voice, style, rate, 0, 1.0, effect, 0.0)
        audio, srt = v["audio"], v.get("srt")
    elif effect and effect != "none":
        audio = str(V.apply_effect(audio, effect))
    layer: dict = {"id": "character", "src": image, "x": 0.5, "y": character_y, "height": character_height,
                   "anchor": [0.5, 1.0], "depth": 1.0, "motion": motion, "talk_audio": audio, "talk_motion": True,
                   "shadow": {"opacity": 0.3, "blur": 12, "offset": [0.0, 0.01]}}
    if mouths:
        layer["mouths"] = mouths
        if mouth:
            layer["mouth_pos"] = [mouth.get("x", 0.5), mouth.get("y", 0.62)]
            layer["mouth_width"] = mouth.get("width", 0.18)
    else:
        m = dict(mouth or {"x": 0.5, "y": 0.62, "width": 0.12})
        if skin_color and "cover" not in m:
            m["cover"] = skin_color
        layer["mouth"] = m
    if eyes:
        layer["blink"] = {"eyes": eyes, "color": skin_color or "#f1c7a3"}
    layers: list[dict] = []
    if particles:
        layers.append({"type": "particles", "kind": particles, "count": 70, "depth_range": [0.7, 4], "z": 3})
    layers.append(layer)
    if title:
        layers.append({"type": "text", "text": title, "font": font or None, "size": 0.05, "stroke": 6, "x": 0.5,
                       "y": 0.1, "fixed": True, "enter": "pop"})
    scene = {"width": width, "height": height, "fps": 30, "duration": "auto", "audio": audio,
             "background": background or {"gradient": ["#8EC5FC", "#E0C3FC"], "angle": 90},
             "camera": {"preset": camera, "amount": 0.6}, "post": {"vignette": 0.25}, "layers": layers}
    if subtitles and srt:
        scene["subtitles"] = srt
        scene["subtitle_style"] = {"font": font or None, "size": 0.035, "y": 0.84}
    prev = R.preview(scene, [1.0])[0]
    res = R.render(scene, output or None)
    res.update({"audio": audio, "preview": prev, "scene": scene})
    return res


@tool()
def photo_to_25d(image: str, move: str = "dolly_in", depth: str = "auto", duration: float = 5.0, amount: float = 1.0,
                 width: int = 1080, height: int = 1920, fps: int = 30, invert_depth: bool = False, loop: bool = False,
                 audio: str = "", output: str = "") -> dict:
    """Turn a still image into a 2.5D parallax ('3D photo') video.
    move: dolly_in, dolly_out, orbit, pan_left, pan_right, tilt_up, tilt_down, swing, zoom_parallax, float, circle.
    depth: 'auto' (heuristic), path to a depth map (white = near; best quality - make one with any depth AI),
    or a transparent PNG cut-out of the subject. amount: strength (0.5 subtle .. 2 strong)."""
    return P.photo_to_25d(image, depth, move, duration, fps, amount, width, height, invert_depth, loop, audio or None,
                          output or None)


# ======================================================================= finishing
@tool()
def compose_video(video: str, voice: str = "", music: str = "", music_volume: float = 0.18, duck: bool = True,
                  subtitles: str = "", subtitle_style: dict | None = None, platform: str = "", fit: str = "cover",
                  keep_original_audio: bool = True, output: str = "") -> dict:
    """Add voice-over and background music (auto-ducked under the voice), burn subtitles and resize for a
    platform: reels, facebook_reels, tiktok, shorts, story, feed_square, feed_portrait, youtube, meta_ai.
    fit: cover (crop) | contain (blurred background bars).
    subtitle_style: {"font":"Hind Siliguri","size":0.035,"color":"#fff","stroke_color":"#000","bg":"#00000099","y":0.8}"""
    return C.compose(video, voice or None, music or None, music_volume, duck, subtitles or None, subtitle_style,
                     platform or None, fit, keep_original_audio, output or None)


@tool()
def join_clips(clips: list[str], transition: str = "fade", transition_duration: float = 0.5, output: str = "") -> dict:
    """Join clips with transitions (fade, fadeblack, wipeleft, slideleft, circleopen, dissolve, zoomin, cut, ...)."""
    return C.concat(clips, transition, transition_duration, output or None)


# ======================================================================= prompts for other AIs
@tool()
def motion_prompt(subject: str, action: str = "idle", style: str = "2d_cartoon", camera: str = "static",
                  setting: str = "", mood: str = "", duration: int = 6, aspect: str = "9:16", dialogue: str = "",
                  language: str = "", extra: str = "", platform: str = "meta_ai") -> dict:
    """Build a clean image-to-video / text-to-video prompt for Meta AI (Muse), Veo, Kling, Runway, Sora etc.
    style: 2d_cartoon, 2d_anime, 2d_flat_vector, 2d_storybook, 2d_paper_cutout, 2_5d_parallax, 2_5d_diorama,
    2_5d_isometric, 3d_pixar_like, claymation, motion_comic, realistic (or free text).
    action: talk, walk, run, dance, wave, jump, idle, think, laugh, point, fly, turn (or free text)."""
    return PR.motion_prompt(subject, action, style, camera, setting, mood, duration, aspect, dialogue, language,
                            extra, platform)


@tool()
def character_sheet_prompt(name: str, description: str, style: str = "2d_cartoon", outfit: str = "",
                           palette: str = "") -> dict:
    """Prompts for a consistent character: turnaround sheet + separated puppet parts + mouth set for lip-sync."""
    return PR.character_sheet_prompt(name, description, style, outfit, palette)


@tool()
def storyboard(script: str, style: str = "2d_cartoon", aspect: str = "9:16", shot_seconds: int = 5) -> dict:
    """Split a script (Bangla or English) into shots with a camera move and ready video prompt per shot."""
    return PR.storyboard(script, style, aspect, shot_seconds)


def main() -> None:
    ap = argparse.ArgumentParser(description="motion-voice MCP server")
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--cloud", action="store_true", help="HTTP + token + file downloads + upload page (for hosting online)")
    ap.add_argument("--host", default=os.environ.get("MOTIONVOICE_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", os.environ.get("MOTIONVOICE_PORT", "8765"))))
    a = ap.parse_args()
    if a.cloud:
        from .cloud import serve
        serve(mcp, a.host if a.host != "127.0.0.1" else "0.0.0.0", a.port)
        return
    if not a.http:
        mcp.run()
        return
    if _V2:
        mcp.run("streamable-http", host=a.host, port=a.port)
    else:
        mcp.settings.host = a.host
        mcp.settings.port = a.port
        mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
