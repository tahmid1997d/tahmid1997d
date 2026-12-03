import os
import uuid
import math
import requests
import edge_tts
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image
from moviepy.editor import (
    ImageClip,
    ColorClip,
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    concatenate_videoclips,
    afx,
)

# Pillow 10+ compatibility patch for MoviePy 1.0.3
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

app = FastAPI(
    title="Muse 2D/2.5D Animation & Multilingual Voice Server",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("output", exist_ok=True)
os.makedirs("assets", exist_ok=True)
app.mount("/output", StaticFiles(directory="output"), name="output")

# Multilingual Neural Voices (Free via Microsoft Edge-TTS)
VOICE_MAP = {
    "bn_male": "bn-BD-PradeepNeural",
    "bn_female": "bn-BD-NabanitaNeural",
    "bn_in_male": "bn-IN-BashkarNeural",
    "bn_in_female": "bn-IN-TanishaaNeural",
    "en_male": "en-US-GuyNeural",
    "en_female": "en-US-AriaNeural",
    "en_cartoon": "en-US-AnaNeural",
    "hi_male": "hi-IN-MadhurNeural",
    "hi_female": "hi-IN-SwaraNeural",
    "ur_male": "ur-PK-AsadNeural",
    "ur_female": "ur-PK-UzmaNeural",
    "ar_male": "ar-SA-HamedNeural",
    "ar_female": "ar-SA-ZariyahNeural",
}

# Expressive Emotion & Tone Presets
EMOTION_PRESETS = {
    "whisper": {"rate": "-22%", "pitch": "-14Hz"},   # নিচু স্বর / ফিসফিসানি / গম্ভীর
    "sad":     {"rate": "-15%", "pitch": "-8Hz"},    # নরম / দুঃখী
    "normal":  {"rate": "+0%",  "pitch": "+0Hz"},    # স্বাভাবিক
    "excited": {"rate": "+16%", "pitch": "+12Hz"},   # উৎসাহী / কার্টুন স্টাইল
    "shout":   {"rate": "+25%", "pitch": "+22Hz"},   # উঁচু স্বর / চিল্লানো / মিছিল
    "angry":   {"rate": "+18%", "pitch": "-6Hz"},    # রাগী / ভারী কণ্ঠ
    "kid":     {"rate": "+10%", "pitch": "+28Hz"},   # বাচ্চা বা ফানি কার্টুন ভয়েস
}


class Scene(BaseModel):
    text: str
    voice: str = "bn_male"
    emotion: str = "normal"            # whisper, sad, normal, excited, shout, angry, kid
    bg_image: Optional[str] = "street_bg.png"   # Filename in assets/ OR an https:// image URL
    char_image: Optional[str] = None            # Transparent PNG in assets/ OR an https:// URL
    camera_effect: str = "zoom_in"     # zoom_in, zoom_out, pan_left, pan_right, static
    char_motion: str = "talk_bounce"   # talk_bounce, float, static
    bg_sfx: Optional[str] = None       # e.g., crowd_rally.wav, meeting.mp3
    sfx_volume: float = 0.35


class VideoRequest(BaseModel):
    project_name: str = "muse_cartoon"
    resolution: str = "1920x1080"      # "1920x1080" (landscape) or "1080x1920" (shorts/reels)
    fps: int = 24
    scenes: List[Scene]


def resolve_asset(asset_ref: Optional[str], job_id: str, prefix: str) -> Optional[str]:
    """Resolves a local file from assets/ or downloads it if it's an HTTP(S) URL."""
    if not asset_ref:
        return None
    if asset_ref.startswith("http://") or asset_ref.startswith("https://"):
        ext = os.path.splitext(asset_ref.split("?")[0])[1] or ".png"
        local_path = f"output/{job_id}_{prefix}{ext}"
        try:
            r = requests.get(asset_ref, timeout=20)
            r.raise_for_status()
            with open(local_path, "wb") as f:
                f.write(r.content)
            return local_path
        except Exception:
            return None
    local_path = os.path.join("assets", asset_ref)
    return local_path if os.path.exists(local_path) else None


async def generate_voice(text: str, voice_key: str, emotion: str, out_path: str):
    voice_id = VOICE_MAP.get(voice_key, "bn-BD-PradeepNeural")
    preset = EMOTION_PRESETS.get(emotion, EMOTION_PRESETS["normal"])
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice_id,
        rate=preset["rate"],
        pitch=preset["pitch"],
    )
    await communicate.save(out_path)


@app.get("/health")
def health():
    return {"status": "ok", "service": "Muse 2D/2.5D Animation Server"}


@app.get("/assets")
def list_assets():
    files = sorted(os.listdir("assets"))
    images = [f for f in files if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    audio = [f for f in files if f.lower().endswith((".mp3", ".wav", ".ogg"))]
    return {
        "available_images": images,
        "available_sfx": audio,
        "available_voices": list(VOICE_MAP.keys()),
        "available_emotions": list(EMOTION_PRESETS.keys()),
    }


@app.post("/render")
async def render_animation(req: VideoRequest, request: Request):
    if not req.scenes:
        raise HTTPException(status_code=400, detail="At least one scene is required.")

    try:
        width, height = map(int, req.resolution.lower().split("x"))
    except Exception:
        width, height = 1920, 1080

    job_id = str(uuid.uuid4())[:8]
    clips = []

    for idx, scene in enumerate(req.scenes):
        voice_file = f"output/{job_id}_voice_{idx}.mp3"
        await generate_voice(scene.text, scene.voice, scene.emotion, voice_file)
        voice_audio = AudioFileClip(voice_file)
        duration = max(voice_audio.duration + 0.4, 1.2)

        # 1. Background Layer (2.5D Parallax Camera Movement)
        bg_path = resolve_asset(scene.bg_image, job_id, f"bg_{idx}")
        if bg_path:
            bg_clip = ImageClip(bg_path).set_duration(duration)
            # Scale to cover frame with margin for zoom/pan
            scale_factor = max(width / bg_clip.w, height / bg_clip.h) * 1.18
            bg_clip = bg_clip.resize(scale_factor)

            if scene.camera_effect == "zoom_in":
                bg_clip = bg_clip.resize(lambda t: 1.0 + 0.035 * t).set_position("center")
            elif scene.camera_effect == "zoom_out":
                bg_clip = bg_clip.resize(lambda t: max(0.85, 1.15 - 0.035 * t)).set_position("center")
            elif scene.camera_effect == "pan_left":
                bg_clip = bg_clip.set_position(lambda t: (int(-40 * t), "center"))
            elif scene.camera_effect == "pan_right":
                bg_clip = bg_clip.set_position(lambda t: (int(-80 + 40 * t), "center"))
            else:
                bg_clip = bg_clip.set_position("center")
        else:
            bg_clip = ColorClip(size=(width, height), color=(30, 41, 59), duration=duration)

        layers = [bg_clip]

        # 2. Foreground Character Layer (2.5D Depth + Talking Bounce Animation)
        char_path = resolve_asset(scene.char_image, job_id, f"char_{idx}")
        if char_path:
            target_char_h = int(height * 0.72)
            char_clip = ImageClip(char_path).set_duration(duration).resize(height=target_char_h)

            base_y = height - target_char_h + 20
            if scene.char_motion == "talk_bounce":
                # Subtle energetic cartoon bounce while speaking
                freq = 10.0 if scene.emotion in ("shout", "excited", "angry") else 6.0
                amp = 10 if scene.emotion in ("shout", "excited") else 5
                char_clip = char_clip.set_position(
                    lambda t, by=base_y, f=freq, a=amp: ("center", int(by - abs(math.sin(t * f)) * a))
                )
            elif scene.char_motion == "float":
                char_clip = char_clip.set_position(
                    lambda t, by=base_y: ("center", int(by + math.sin(t * 2.5) * 14))
                )
            else:
                char_clip = char_clip.set_position(("center", base_y))

            # Subtle 2.5D foreground parallax scale
            if scene.camera_effect == "zoom_in":
                char_clip = char_clip.resize(lambda t: 1.0 + 0.055 * t)
            elif scene.camera_effect == "zoom_out":
                char_clip = char_clip.resize(lambda t: max(0.85, 1.12 - 0.05 * t))

            layers.append(char_clip)

        scene_video = CompositeVideoClip(layers, size=(width, height))

        # 3. Audio Mixing (Voice + Background Crowd/Rally/Meeting SFX)
        sfx_path = resolve_asset(scene.bg_sfx, job_id, f"sfx_{idx}")
        if sfx_path:
            sfx_audio = AudioFileClip(sfx_path)
            if sfx_audio.duration < duration:
                sfx_audio = afx.audio_loop(sfx_audio, duration=duration)
            else:
                sfx_audio = sfx_audio.subclip(0, duration)
            sfx_audio = sfx_audio.volumex(scene.sfx_volume)
            final_audio = CompositeAudioClip([voice_audio, sfx_audio])
        else:
            final_audio = voice_audio

        scene_video = scene_video.set_audio(final_audio)
        clips.append(scene_video)

    final_video = concatenate_videoclips(clips, method="compose")
    safe_name = "".join(c for c in req.project_name if c.isalnum() or c in ("-", "_")) or "cartoon"
    out_filename = f"{safe_name}_{job_id}.mp4"
    out_video = os.path.join("output", out_filename)

    final_video.write_videofile(
        out_video,
        fps=req.fps,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        logger=None,
    )

    base_url = str(request.base_url).rstrip("/")
    return {
        "status": "success",
        "job_id": job_id,
        "video_url": f"{base_url}/output/{out_filename}",
        "relative_path": f"/output/{out_filename}",
    }
