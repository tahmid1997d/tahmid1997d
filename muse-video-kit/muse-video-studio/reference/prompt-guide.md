# Muse (Meta AI) prompt guide: smooth motion and video design

Write prompts in **English**. Image and video models follow English most reliably.
Put Bangla only in the on-screen text, using `motion.py title` after generating.

---

## 1. The prompt formula (use this order every time)

```
[STYLE] + [SUBJECT + look] + [ACTION, with motion verbs] + [SETTING] + [CAMERA move] + [LIGHT & mood] + [PACE] + [AUDIO]
```

Example:
> **Pixar-style 3D animation.** A fluffy black-and-white tuxedo kitten with huge amber eyes
> **bounces playfully, swats at a red yarn ball and tumbles onto its back, paws in the air,**
> in a bright colourful kids' bedroom. **Slow camera push-in at kitten eye level.**
> Warm morning sunlight, cheerful mood. **Smooth, continuous motion, no cuts.**
> Audio: soft playful music, a tiny happy meow.

### Why this order works
- **Style first** fixes the whole look (3D/Pixar, anime, claymation...).
- **One clear main action** per clip, with 2–3 linked movements. Too many actions make the motion jittery.
- **Camera move as its own sentence.** Models follow it better.
- "smooth, continuous motion, no cuts" asks for one clean take that's easy to edit.

---

## 2. Rules for smooth motion

| Do | Avoid |
|---|---|
| One subject doing one main action | "running, jumping, dancing, eating, singing" all in one clip |
| Physical motion verbs: *bounces, tumbles, sways, glides, spins slowly* | Vague verbs: *moves, does stuff, is active* |
| One camera move per clip | "zoom in then pan left then orbit" |
| Slow or medium pace words: *gently, slowly, playfully* | Very fast action (it smears and morphs) |
| Repeat the same character description in every clip | Changing details between clips (colours, clothes) |
| Ask for a single continuous shot | Asking for cuts inside one generation |
| Keep 3–6 s clips, then join them with `motion.py join` | One long clip that tries to tell the whole story |

**Character consistency:** keep one "character card" and paste it into every prompt, word for word:
> *a fluffy black-and-white tuxedo kitten with huge shiny amber eyes, pink nose, white paws and chest*
> *a little girl, 6, brown pigtails, pink t-shirt with a white star, denim shorts*

---

## 3. Camera move vocabulary (copy-paste)

| Term | What it does | Use for |
|---|---|---|
| `slow push-in` / `dolly in` | Camera moves toward the subject | Emotion, focus |
| `pull-out` / `dolly out` | Moves away to reveal the place | Endings, reveals |
| `orbit around the subject` | Circles around | Hero moments, product |
| `tracking shot following the kitten` | Moves alongside | Running, chasing |
| `low angle at kitten eye level` | Camera low on the ground | Cute pet and kid scenes |
| `top-down overhead shot` | From above | Table, play mat |
| `handheld, gentle sway` | Natural, home-video feel | Funny / real feel |
| `static camera, locked off` | No camera motion | Best for clean edits and talking |
| `crane up` | Rises up | Big openings |
| `whip pan` | Very fast pan (blur) | Transitions; add the cut yourself |

---

## 4. Style vocabulary

- **3D kids' cartoon:** `Pixar-style 3D animation, soft global illumination, rounded shapes, saturated colours`
- **2D cartoon:** `2D hand-drawn cartoon, clean outlines, flat colours, Saturday-morning style`
- **Claymation:** `stop-motion claymation, visible fingerprints, handmade set`
- **Anime:** `anime style, cel shading, vibrant sky`
- **Realistic:** `photorealistic, shot on 35mm, shallow depth of field, natural light`
- **Storybook:** `soft watercolour storybook illustration, gentle textures`

Mood and light: `golden hour`, `warm morning sunlight`, `cozy evening lamp light`, `bright cheerful daylight`, `dreamy pastel`.

---

## 5. Ready-made templates

**Funny pet scene (5 s)**
> Pixar-style 3D animation. [CHARACTER CARD kitten] sneaks up behind a sleeping golden puppy and gently pats its nose with one paw; the puppy sneezes and the kitten jumps back in surprise, fur puffed up. Cosy living room. Static camera at floor level. Bright daylight, funny mood. Smooth continuous motion, no cuts. Audio: tiny sneeze, surprised meow, playful music.

**Kids playing (5 s)**
> Pixar-style 3D animation. [CHARACTER CARD girl] and [CHARACTER CARD boy] spin in a circle holding hands and laughing, then fall onto soft grass. Sunny park with swings. Slow orbit around them. Warm golden light, joyful mood. Smooth continuous motion. Audio: children laughing, light ukulele music.

**Nursery rhyme dance (4 s)**
> Pixar-style 3D animation. [CHARACTER CARD kitten] dances on two legs, swaying left and right to the beat, tail waving, big smile. Colourful kids' room. Static camera, kitten centred, full body visible. Bright cheerful colours. Smooth rhythmic motion, no cuts. Audio: bouncy nursery rhyme music.

**Talking character (4 s)**
> Pixar-style 3D animation. Close-up of [CHARACTER CARD kitten] looking at the camera and speaking happily: "Let's play together!" Mouth moves clearly with the words, ears twitch. Soft blurred bedroom background. Static camera, eye level. Warm light. Audio: cute child-like voice saying the line.

**Product / promo (4 s)**
> Clean 3D render. A [PRODUCT] rotates slowly on a glossy pedestal, soft reflections, light sweeps across it. Orbit 90 degrees around the product. Studio lighting on a gradient background. Smooth slow motion. Audio: soft whoosh, minimal beat.

**Opening shot (3 s)**
> [STYLE]. Wide establishing shot of [PLACE] at sunrise, birds flying, gentle breeze in the trees. Slow crane up. Warm light. Smooth continuous motion.

**Ending (3 s)**
> [STYLE]. [CHARACTERS] wave at the camera together, smiling, hearts and sparkles floating up. Slow pull-out. Warm light, happy mood.

---

## 6. From Muse to a finished video (edit recipe)

1. Make **3–6 clips** of 3–6 s each, using the same character card in every prompt.
2. Download them, then fix the colours so all clips match:
   `motion.py look clip.mp4 clip_k.mp4 --style kids`
3. Add energy at key moments:
   - punch on a funny moment: `motion.py snap ... --at 1.8 --zoom 1.3`
   - impact: `motion.py shake ... --at 2.1`
   - slow-mo on the best moment: `motion.py ramp ... --at 1.5 --dur 1 --speed 0.4`
4. Join them with transitions:
   `motion.py join c1.mp4 c2.mp4 c3.mp4 -o story.mp4 --trans smoothleft --tdur 0.4`
5. Add a title, Bangla or English:
   `motion.py title story.mp4 story_t.mp4 --text "মিউ মিউ বিড়াল" --pos top --box`
6. Make it smoother if the clip looks choppy: `motion.py smooth story_t.mp4 story_60.mp4`
7. Export for every platform:
   `export.py story_t.mp4 reels youtube square --enhance`

### Which transition for which mood
- Cute or kids: `fade`, `circleopen`, `smoothleft`
- Funny or energetic: `zoomin`, `slideleft`, `fadewhite` (with `flash`)
- Dreamy: `dissolve`, `hblur`
- Variety: `mix` uses a different transition at every cut
