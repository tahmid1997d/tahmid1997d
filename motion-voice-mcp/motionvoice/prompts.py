"""Prompt builder for AI image/video generators (Meta AI / Muse, Veo, Kling, Runway, Sora, Higgsfield, ...).

Produces consistent, structured prompts for characters, 2D / 2.5D styles, movement and camera, plus a
character sheet prompt so the same character stays consistent across shots.
"""
from __future__ import annotations

STYLES = {
    "2d_cartoon": "flat 2D cartoon animation, clean bold outlines, cel shading, vibrant limited palette, smooth 12fps-on-2s feel",
    "2d_anime": "2D anime style, crisp line art, cel shading, expressive eyes, painted backgrounds",
    "2d_flat_vector": "flat vector motion graphics, geometric shapes, no outlines, soft gradients, explainer-video style",
    "2d_storybook": "hand-painted 2D storybook illustration, watercolor and gouache textures, soft paper grain",
    "2d_paper_cutout": "paper cut-out animation, layered construction paper, visible paper edges and drop shadows",
    "2_5d_parallax": "2.5D layered parallax animation, flat painted layers separated in depth, camera moves reveal depth",
    "2_5d_diorama": "2.5D miniature diorama look, tilt-shift depth of field, layered cardboard sets, soft studio light",
    "2_5d_isometric": "2.5D isometric illustration, clean isometric perspective, soft shadows, toy-like",
    "3d_pixar_like": "stylised 3D family-animation look, soft subsurface skin, big expressive eyes, warm cinematic lighting",
    "claymation": "stop-motion claymation, fingerprint clay texture, slightly jittery handmade movement",
    "motion_comic": "motion comic, inked panels, halftone texture, subtle limb and camera motion",
    "realistic": "photorealistic, natural lighting, shallow depth of field, cinematic color grade",
}

CAMERA = {
    "static": "locked-off static camera", "dolly_in": "slow dolly-in towards the subject",
    "dolly_out": "slow dolly-out revealing the scene", "pan_left": "smooth pan left", "pan_right": "smooth pan right",
    "tilt_up": "slow tilt up", "tilt_down": "slow tilt down", "orbit": "slow 30-degree orbit around the subject",
    "crane_up": "crane shot rising up", "tracking": "tracking shot following the subject side-on",
    "handheld": "subtle handheld camera with natural sway", "zoom_in": "gentle push-in zoom",
    "vertigo": "dolly-zoom (vertigo) effect", "close_up": "close-up shot", "wide": "wide establishing shot",
    "over_shoulder": "over-the-shoulder shot", "low_angle": "low-angle hero shot", "top_down": "top-down overhead shot",
}

MOVEMENT_HINTS = {
    "talk": "talking naturally to camera with accurate lip movement, small head nods and hand gestures",
    "walk": "walking with a natural gait cycle, arms swinging, slight body bob",
    "run": "running energetically, dynamic stride, hair and clothes reacting",
    "dance": "dancing rhythmically, fluid full-body movement",
    "wave": "waving hello with one hand, friendly smile",
    "jump": "jumping with anticipation squash and stretch, soft landing",
    "idle": "subtle idle breathing, blinking, tiny weight shifts",
    "think": "thinking pose, hand on chin, eyes looking up",
    "laugh": "laughing, shoulders shaking, eyes squinting",
    "point": "pointing at something off-screen with excitement",
    "fly": "flying gracefully, gentle banking turns",
    "turn": "turning around to face camera",
}


def motion_prompt(subject: str, action: str = "idle", style: str = "2d_cartoon", camera: str = "static",
                  setting: str = "", mood: str = "", duration: int = 6, aspect: str = "9:16", dialogue: str = "",
                  language: str = "", extra: str = "", platform: str = "meta_ai") -> dict:
    st = STYLES.get(style, style)
    cam = CAMERA.get(camera, camera)
    act = MOVEMENT_HINTS.get(action, action)
    parts = [f"{subject}, {act}."]
    if setting:
        parts.append(f"Setting: {setting}.")
    parts.append(f"Style: {st}.")
    parts.append(f"Camera: {cam}.")
    if mood:
        parts.append(f"Mood and lighting: {mood}.")
    if dialogue:
        lang = f" in {language}" if language else ""
        parts.append(f'The character says{lang}: "{dialogue}"')
    parts.append("Smooth consistent motion, stable character design, no morphing, no extra limbs, no text artifacts.")
    if extra:
        parts.append(extra)
    prompt = " ".join(parts)
    negative = ("blurry, flicker, morphing face, deformed hands, extra fingers, inconsistent character, watermark, "
                "garbled text, jitter, low quality")
    tips = {
        "meta_ai": "In Meta AI: use 'Imagine' to make the key image first, then 'Animate'. Keep prompts in English for "
                   "best motion results; put Bangla lines as dialogue only. Upload a character image to keep the look.",
        "veo": "Veo understands camera terms and dialogue in quotes; add audio cues (ambient sound) at the end.",
        "kling": "Kling: add the character image as start frame; keep one main action per 5s clip.",
        "runway": "Runway: use image-to-video with this text as motion prompt; reduce camera words if subject drifts.",
    }
    return {"prompt": prompt, "negative_prompt": negative, "duration_seconds": duration, "aspect_ratio": aspect,
            "tip": tips.get(platform, "Use the image-to-video mode with a character reference for consistency.")}


def character_sheet_prompt(name: str, description: str, style: str = "2d_cartoon", outfit: str = "",
                           palette: str = "") -> dict:
    st = STYLES.get(style, style)
    p = (f"Character turnaround sheet of {name}: {description}. {('Outfit: ' + outfit + '. ') if outfit else ''}"
         f"{('Color palette: ' + palette + '. ') if palette else ''}Front view, 3/4 view, side view and back view, "
         f"full body, neutral standing pose, plus a row of facial expressions (happy, sad, angry, surprised, talking) "
         f"and mouth shapes for lip-sync (closed, A, E, O, U, F/V). Plain white background, consistent proportions. Style: {st}.")
    parts = (f"{name}, {description}, {st}. Separate parts on a plain background for 2D puppet rigging: head without "
             f"mouth, torso, left arm, right arm, left leg, right leg, and a mouth set (rest, open, wide, round, closed), "
             f"each part isolated with space around it.")
    return {"character_sheet": p, "puppet_parts": parts,
            "tip": "Generate the sheet once, cut out parts (remove background), then use them as layers with "
                   "parent/anchor in render_scene for a reusable puppet."}


def storyboard(script: str, style: str = "2d_cartoon", aspect: str = "9:16", shot_seconds: int = 5) -> dict:
    """Split a script into shots (by sentence/line) with a ready prompt per shot."""
    import re
    lines = [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+", script) if s.strip()]
    cams = ["wide", "dolly_in", "close_up", "orbit", "pan_right", "low_angle", "tracking", "zoom_in"]
    shots = []
    for i, ln in enumerate(lines):
        shots.append({
            "shot": i + 1, "line": ln, "camera": cams[i % len(cams)], "duration": shot_seconds,
            "prompt": motion_prompt("the main character", "talk" if '"' in ln or "বল" in ln else "idle", style,
                                    cams[i % len(cams)], extra=f"Scene beat: {ln}", aspect=aspect)["prompt"],
        })
    return {"shots": shots, "count": len(shots)}
