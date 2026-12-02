# Muse Video Kit

Meta Muse (বা যেকোনো AI ভিডিও) দিয়ে ভালো, মসৃণ মোশনের ভিডিও বানানোর কিট।

```
muse-video-studio/              ← এটাই Claude স্কিল (পুরো ফোল্ডার)
├── SKILL.md                    ← Claude-এর জন্য নির্দেশনা
├── reference/prompt-guide.md   ← Muse prompt গাইড (ফর্মুলা, ক্যামেরা, স্টাইল, টেমপ্লেট)
└── scripts/
    ├── motion.py               ← মোশন প্রিসেট ও ট্রানজিশন
    └── export.py               ← রেজোলিউশন প্রিসেট
```

## কাজের ধারা
1. **Prompt:** `prompt-guide.md` থেকে ফর্মুলা আর টেমপ্লেট নিয়ে Muse-এ ৩–৬ সেকেন্ডের ক্লিপ বানান। প্রতিটা prompt-এ চরিত্রের বর্ণনা হুবহু একই রাখুন।
2. **মোশন:** ক্লিপে zoom, shake, slow-mo, রঙ, টাইটেল বসান।
3. **জোড়া:** ট্রানজিশন দিয়ে ক্লিপগুলো জুড়ুন।
4. **এক্সপোর্ট:** এক কমান্ডে Reels, Shorts, YouTube সব সাইজে বের করুন।

## মোশন প্রিসেট (`motion.py`)
| কমান্ড | কাজ |
|---|---|
| `push` | ধীরে zoom in/out (Ken Burns / Dolly) |
| `snap` | মুহূর্তে ঝটকা zoom (Snap Zoom / Digital Zoom) |
| `shake` | ক্যামেরা কাঁপানো (ধাক্কা, হাসির মুহূর্ত) |
| `flash` | সাদা ঝলক (Zoom-through cut, বিটে) |
| `ramp` | মসৃণ slow-motion অংশ (Speed ramp) |
| `look` | রঙের স্টাইল: vivid, warm, cool, cinematic, cartoon, dreamy, vintage, bw, kids |
| `title` | অ্যানিমেটেড টাইটেল, বাংলা ও ইংরেজি দুটোই |
| `join` | ট্রানজিশন দিয়ে জোড়া: fade, zoomin, smoothleft, circleopen, radial, pixelize ইত্যাদি ১৮টা, বা `mix` |
| `smooth` | 60fps-এ মসৃণ করা (মাঝের ফ্রেম তৈরি করে) |

## রেজোলিউশন প্রিসেট (`export.py`)
| প্রিসেট | সাইজ | কোথায় |
|---|---|---|
| reels / shorts / tiktok / story | 1080×1920 | Instagram, Facebook, YouTube Shorts, TikTok |
| feed45 | 1080×1350 | Instagram/Facebook ফিড |
| square | 1080×1080 | স্কয়ার পোস্ট |
| youtube / youtube60 | 1920×1080 (30/60fps) | YouTube |
| youtube4k | 3840×2160 | YouTube 4K |
| whatsapp | 720×1280 | ছোট ফাইল |

উদাহরণ:
```
python3 scripts/motion.py look clip.mp4 clip2.mp4 --style kids
python3 scripts/motion.py snap clip2.mp4 clip3.mp4 --at 1.8 --zoom 1.3
python3 scripts/motion.py join clip3.mp4 b.mp4 c.mp4 -o story.mp4 --trans mix
python3 scripts/motion.py title story.mp4 final.mp4 --text "মিউ মিউ বিড়াল" --pos top --box
python3 scripts/export.py final.mp4 reels youtube square --enhance
```

দরকার: **ffmpeg** আর **Python 3 + Pillow** (`pip install pillow`)। বাংলা টাইটেলের জন্য Noto Sans Bengali ফন্ট লাগবে (Linux: `apt install fonts-noto-core`), আর Windows বা Mac-এ নিজের ফন্ট দিতে `--font` ব্যবহার করুন।

## ইনস্টল
- **Claude Code:** `muse-video-studio` ফোল্ডারটা `~/.claude/skills/`-এ কপি করুন।
- **claude.ai:** `muse-video-studio.zip` আপলোড করুন: Settings → Capabilities → Skills → Upload।
