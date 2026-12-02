---
name: muse-video-studio
description: Plan, prompt and finish short videos made with Meta's Muse (Meta AI) or any AI video generator, using smooth motion, transitions, titles (Bangla or English) and platform exports. Use when the user wants Muse or AI video prompts, wants to edit or polish AI clips, add zoom/shake/slow-mo/transitions/titles, or export for Reels, Shorts, TikTok or YouTube.
---

# Muse Video Studio

This skill covers two jobs:
1. **Before generation:** write prompts that give smooth, consistent clips.
2. **After generation:** polish the clips with `scripts/motion.py`, then export with `scripts/export.py`.

The user may write in Bangla. Reply in the user's language. Write generation prompts in English; on-screen titles can be Bangla.

## 1. Writing prompts

Read `reference/prompt-guide.md` before writing any prompt. The core rules:
- Use the formula: STYLE + SUBJECT + ACTION (motion verbs) + SETTING + CAMERA + LIGHT/MOOD + PACE + AUDIO.
- Give each clip one main action and one camera move, and keep it 3–6 seconds.
- Make a **character card** (an exact description) and paste it word for word into every prompt, so the character stays consistent.
- Add "smooth continuous motion, no cuts". Cuts are added in the edit.
- For a story, give a numbered shot list: shot number, duration, prompt, and the edit planned for it (snap, shake, ramp, transition).

## 2. Editing clips (needs ffmpeg and Python 3 with Pillow)

Run the scripts from this skill's folder. Every command takes an input and writes a new output; it never changes the original.

| Goal | Command |
|---|---|
| Slow cinematic zoom | `python3 scripts/motion.py push in.mp4 out.mp4 --zoom 1.2 --focus 0.5,0.4` |
| Punch zoom on a moment | `python3 scripts/motion.py snap in.mp4 out.mp4 --at 2.0 --zoom 1.35` |
| Camera shake / impact | `python3 scripts/motion.py shake in.mp4 out.mp4 --at 1.5 --dur 0.4` |
| White flash on a beat | `python3 scripts/motion.py flash in.mp4 out.mp4 --at 2.0` |
| Smooth slow motion part | `python3 scripts/motion.py ramp in.mp4 out.mp4 --at 2 --dur 1 --speed 0.4` |
| Colour look | `python3 scripts/motion.py look in.mp4 out.mp4 --style kids` (vivid, warm, cool, cinematic, cartoon, dreamy, vintage, bw, kids) |
| Animated title | `python3 scripts/motion.py title in.mp4 out.mp4 --text "মিউ মিউ\nচলো খেলি" --pos top --box` |
| Join with transitions | `python3 scripts/motion.py join a.mp4 b.mp4 -o out.mp4 --trans zoomin --tdur 0.5` (`--trans mix` changes it every cut) |
| Smoother motion (60 fps) | `python3 scripts/motion.py smooth in.mp4 out.mp4 --fps 60` |

Tips:
- Use `--focus x,y` (0..1) to zoom toward the subject's face instead of the centre.
- Put `snap`, `shake` and `flash` on beats or punchlines. Find beats with `hyperframes beats` if it's installed; otherwise listen for them.
- Apply a look to every clip before joining, so colours match.
- `ramp` and `smooth` are slow (motion interpolation). Run them last, on short clips.

## 3. Exporting

```
python3 scripts/export.py final.mp4 reels youtube square --enhance
python3 scripts/export.py final.mp4 all --fit blur
python3 scripts/export.py --list
```
- `--fit blur` (default) puts a 16:9 video on a blurred copy of itself for 9:16, so nothing is cut off.
- `--fit crop` fills the frame and cuts the edges; use it when the subject is centred.
- `--smooth` interpolates frames for 60 fps presets such as `youtube60`.
- `--enhance` adds a light denoise, sharpen and colour pop.

Presets: reels, shorts, tiktok, story (1080x1920), feed45 (1080x1350), square (1080x1080), youtube (1920x1080), youtube60, youtube4k (3840x2160), whatsapp (720x1280).

## 4. Checking the result

After each export, grab a frame (`ffmpeg -ss 2 -i out.mp4 -frames:v 1 check.png`) and look at it. Check that titles are readable, nothing important is cropped, and colours match between clips. If a tool fails, show the user the ffmpeg error. Don't claim it worked.

## Limits to tell the user

- These tools add camera motion, timing and effects on top of clips. They can't make characters move. Character motion has to come from the generator (Muse, Veo, Kling...).
- Muse's own features change often. If a user asks what Muse can do, check current information instead of assuming.
