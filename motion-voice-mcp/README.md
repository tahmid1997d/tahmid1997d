# Motion Voice MCP 🎙️🎬

**ফ্রি ভয়েস (TTS) + লিপসিঙ্ক + 2D / 2.5D অ্যানিমেশন + সব ধরনের মুভমেন্ট — একটাই MCP সার্ভার, যেকোনো AI-তে চলে।**
Claude, ChatGPT, Cursor, Gemini CLI, VS Code Copilot, LM Studio… যেকোনো MCP ক্লায়েন্টে।

ElevenLabs-এর টোকেন লাগবে না:

| Provider | খরচ | কী লাগে | বাংলা ভয়েস |
|---|---|---|---|
| `edge` (ডিফল্ট) | ফ্রি, কোনো key লাগে না | ইন্টারনেট | `bn-BD-NabanitaNeural` (মেয়ে), `bn-BD-PradeepNeural` (ছেলে), `bn-IN-TanishaaNeural`, `bn-IN-BashkarNeural` |
| `gemini` | ফ্রি টায়ার | `GEMINI_API_KEY` ([aistudio.google.com/apikey](https://aistudio.google.com/apikey)) | ৩০টা ভয়েস, স্টাইল নির্দেশনা দেওয়া যায় ("হাসিখুশি বাচ্চার মতো বলো") |
| `piper` | ফ্রি, পুরো অফলাইন | ডাউনলোড করা `.onnx` ভয়েস | ভাষাভেদে |

তৈরি হওয়া সব ফাইল যায় `~/motionvoice-output` ফোল্ডারে (`MOTIONVOICE_OUTPUT` দিয়ে বদলানো যায়)।

---

## ১. ইনস্টল

### সবচেয়ে সহজ উপায় (এক ক্লিক)
- **Windows:** ফোল্ডারের `install-windows.bat` ফাইলে ডাবল-ক্লিক করুন। Python, ffmpeg, টুল আর Claude Desktop-এর সেটিং — সব নিজে করে নেবে।
  (নীল "Windows protected your PC" এলে **More info → Run anyway**।)
- **Mac:** `install-mac.command`-এ রাইট ক্লিক → **Open**।
- শেষে Claude Desktop পুরো বন্ধ করে আবার খুলুন। চ্যাট বক্সের 🔨/⚙ আইকনে `motion-voice` দেখা যাবে।

### হাতে করে (অভিজ্ঞদের জন্য)

দরকার: **Python 3.10+** আর **ffmpeg**।

```bash
# ffmpeg
winget install ffmpeg          # Windows
brew install ffmpeg            # macOS
sudo apt install ffmpeg        # Linux

# এই ফোল্ডারে
cd motion-voice-mcp
pip install -e .               # অফলাইন piper চাইলে: pip install -e ".[offline]"
```

বাংলা লেখা / সাবটাইটেলের জন্য একটা বাংলা ফন্ট রাখুন (যেমন **Noto Sans Bengali** বা **Hind Siliguri**)।
Windows-এ `Nirmala UI` আগে থেকেই থাকে — সেটা নিজে থেকে খুঁজে নেয়। নির্দিষ্ট ফন্ট চাইলে `MOTIONVOICE_FONT=/path/font.ttf`।

পরীক্ষা: `motion-voice-mcp --help`

## ২. AI-তে যুক্ত করা

### Claude Desktop / Claude Code
`claude_desktop_config.json` (Settings → Developer → Edit Config):
```json
{
  "mcpServers": {
    "motion-voice": {
      "command": "motion-voice-mcp",
      "env": { "GEMINI_API_KEY": "আপনার-key (ঐচ্ছিক)", "MOTIONVOICE_OUTPUT": "C:/Users/you/Videos/motionvoice" }
    }
  }
}
```
Claude Code: `claude mcp add motion-voice -- motion-voice-mcp`

### Cursor / Windsurf / VS Code
`.cursor/mcp.json` বা `.vscode/mcp.json` — একই `command: "motion-voice-mcp"` ব্লক (VS Code-এ চাবি `servers`)।

### Gemini CLI
`~/.gemini/settings.json` → `"mcpServers": { "motion-voice": { "command": "motion-voice-mcp" } }`

### LM Studio / অন্যান্য লোকাল AI
`mcp.json`-এ একই ব্লক।

### ChatGPT, Meta AI-র মতো ওয়েব AI (HTTP মোড)
```bash
motion-voice-mcp --http --port 8765        # http://127.0.0.1:8765/mcp
# ইন্টারনেটে দিতে হলে একটা টানেল:  cloudflared tunnel --url http://localhost:8765
```
তারপর ChatGPT → Settings → Connectors (Developer mode) → টানেলের `https://…/mcp` URL দিন।

> **Meta Muse / Meta AI নিয়ে:** Meta তাদের Muse-এ বাইরের MCP সার্ভার যুক্ত করার কোনো পাবলিক উপায় দেয় বলে আমার জানা নেই। তাই কাজের ধারা হলো —
> এই টুল দিয়ে ভয়েস, লিপসিঙ্ক করা ক্যারেক্টার ভিডিও, 2.5D ক্লিপ বানিয়ে Meta AI / Reels-এ আপলোড করা, আর `motion_prompt` /
> `character_sheet_prompt` / `storyboard` দিয়ে Muse-এর জন্য গোছানো প্রম্পট বানানো। `compose_video(platform="reels")` সরাসরি 1080×1920 রিলস সাইজ দেয়।

---

## ২খ. অনলাইনে সবসময় চালু রাখা (Hugging Face — ফ্রি)

কম্পিউটার বন্ধ থাকলেও ফোন/ব্রাউজার থেকে Claude.ai বা ChatGPT দিয়ে ব্যবহার করা যাবে।

1. [huggingface.co](https://huggingface.co/join)-এ ফ্রি অ্যাকাউন্ট খুলুন।
2. **New Space** → নাম দিন (যেমন `motionvoice`) → SDK: **Docker** → **Blank** → Hardware: **CPU basic (Free)** →
   ভিজিবিলিটি **Private** → **Create Space**।
3. Space-এর **Files** ট্যাব → **Add file → Upload files** → `motion-voice-online-huggingface.zip`-এর ভেতরের সব ফাইল/ফোল্ডার
   (Dockerfile, README.md, pyproject.toml, motionvoice) টেনে ছেড়ে দিন → **Commit**।
4. **Settings → Variables and secrets → New secret**:
   - `MOTIONVOICE_TOKEN` = লম্বা একটা গোপন শব্দ (যেমন `tahmid-7Hq92kLmZ4xPr`) — এটা পাসওয়ার্ডের কাজ করে
   - (ঐচ্ছিক) `GEMINI_API_KEY`
5. ২–৫ মিনিট পর স্ট্যাটাস **Running** হবে। আপনার লিংক:
   - MCP: `https://<ইউজারনেম>-motionvoice.hf.space/<TOKEN>/mcp`
   - আপলোড পেজ: `https://<ইউজারনেম>-motionvoice.hf.space/<TOKEN>/upload`
6. **Claude.ai** → Settings → Connectors → **Add custom connector** → MCP লিংকটা দিন।
   **ChatGPT** → Settings → Connectors → Advanced → Developer mode → Create → একই লিংক, Authentication: None।

তৈরি ভিডিও/ভয়েসের ডাউনলোড লিংক AI নিজেই দেবে (`video_url`, `audio_url`)। ছবি দিতে আপলোড পেজে আপলোড করে নামটা AI-কে বলুন,
অথবা যেকোনো ছবির ইন্টারনেট লিংক দিন। ফ্রি Space ৪৮ ঘণ্টা কেউ ব্যবহার না করলে ঘুমিয়ে যায়, লিংকে ঢুকলে ১–২ মিনিটে আবার জাগে।
সার্ভার রিস্টার্ট হলে পুরনো ফাইল মুছে যায় — দরকারি ভিডিও ডাউনলোড করে রাখবেন।

## ৩. টুলগুলো (১৫টা)

| টুল | কাজ |
|---|---|
| `list_voices` | ভয়েস তালিকা (`language="bn"`) |
| `text_to_speech` | লেখা → ভয়েস + শব্দভিত্তিক টাইমিং + `.srt` সাবটাইটেল |
| `voice_effect` | যেকোনো অডিওতে (নিজের রেকর্ডিংও) ক্যারেক্টার ভয়েস: `cartoon, chipmunk, child, deep, giant, monster, old, robot, alien, radio, phone, echo, cave, hall, ghost, narrator` |
| `dialogue_to_speech` | একাধিক চরিত্রের সংলাপ → এক ট্র্যাক + কে কখন কথা বলে তার টাইমলাইন |
| `lipsync_from_audio` | অডিও → মুখের আকার (Rhubarb-ফরম্যাট JSON, After Effects/Blender/Moho-তেও কাজে লাগে) |
| `talking_character` | **এক ধাপে কথা বলা কার্টুন**: ছবি + লেখা → ভয়েস, ঠোঁট নড়া, চোখ পিটপিট, শরীর দোলা, ক্যামেরা মুভ, সাবটাইটেল |
| `render_scene` | পূর্ণ 2D/2.5D দৃশ্য (লেয়ার, প্যারালাক্স, পাপেট রিগ, পার্টিকেল, টেক্সট) → MP4 / WebM / স্বচ্ছ MOV / GIF / PNG |
| `preview_scene` | রেন্ডারের আগে কয়েকটা ফ্রেম ছবি — AI নিজে দেখে ঠিক করতে পারে |
| `photo_to_25d` | একটা ছবি → 2.5D "3D ফটো" ক্যামেরা মুভ (dolly, orbit, pan, swing…) |
| `compose_video` | ভয়েস + মিউজিক (ভয়েসের সময় মিউজিক নিজে থেকে কমে যায়) + বাংলা সাবটাইটেল + প্ল্যাটফর্ম সাইজ |
| `join_clips` | ক্লিপ জোড়া, ট্রানজিশনসহ (fade, wipe, slide, circleopen, zoomin…) |
| `motion_prompt` | Meta AI / Veo / Kling / Runway-এর জন্য মুভমেন্ট + ক্যামেরা + স্টাইল প্রম্পট |
| `character_sheet_prompt` | একই চরিত্র বারবার একরকম রাখতে টার্নঅ্যারাউন্ড শিট + পাপেট পার্টস + মুখের সেট |
| `storyboard` | স্ক্রিপ্ট → শট লিস্ট, প্রতিটায় ক্যামেরা আর প্রম্পট |
| `list_presets` | সব প্রিসেট + scene-এর পূর্ণ গঠন |

**মুভমেন্ট প্রিসেট (২৭):** float, bob, bounce, jump, sway, pendulum, wave, nod, headshake, talk, breathe, idle, pulse, heartbeat,
wobble, spin, flip, orbit, figure8, shake, tremble, drift, walk, run, flicker, glitch, leaf
**ঢোকা/বেরোনো:** fade, slide_left/right/up/down, pop, zoom, drop, rise, spin
**ক্যামেরা:** dolly_in/out, zoom_in/out, pan_left/right, tilt_up/down, truck_dolly, crane_up, push_rotate, vertigo, orbit, handheld + depth-of-field
**পার্টিকেল:** snow, rain, sparkle, stars, fireflies, dust, bubbles, embers, confetti, petals, leaves
**এছাড়া:** কীফ্রেম + ১৪টা easing, স্প্লাইন পাথ ধরে চলা (দিক অনুযায়ী মুখ ঘোরানো), parent/anchor দিয়ে পাপেট রিগ, ছায়া, ভিনিয়েট, গ্রেইন, লেটারবক্স।

---

## ৪. AI-কে যা বলবেন (উদাহরণ)

- *"kid.png ছবিটা দিয়ে একটা কথা বলা ভিডিও বানাও, বলবে 'আসসালামু আলাইকুম, আমি টুটুল'। কার্টুন ভয়েস, sparkle পার্টিকেল।"*
- *"মিনা আর রাজুর এই সংলাপটা দুই আলাদা ভয়েসে বানাও, তারপর দুজনকে পাশাপাশি দাঁড় করিয়ে যে কথা বলছে শুধু তার মুখ নড়াও।"*
- *"village.jpg থেকে 2.5D orbit ক্লিপ বানাও, তারপর ভয়েস আর মিউজিক দিয়ে রিলস সাইজে এক্সপোর্ট করো।"*
- *"এই গল্পটার জন্য Meta AI-তে দেওয়ার মতো শট বাই শট প্রম্পট বানাও, 2.5D parallax স্টাইলে।"*

## ৫. Scene উদাহরণ

[`examples/park-scene.json`](examples/park-scene.json) — আকাশ, পাহাড়, গাছ, মাটি আলাদা depth-এ (2.5D প্যারালাক্স), ঝরে পড়া পাপড়ি,
কথা বলা ও চোখ পিটপিট করা বাচ্চা, পাথ ধরে উড়ে যাওয়া পাখি, বাংলা টাইটেল আর সাবটাইটেল।

```bash
python -c "from motionvoice import render; print(render.render('examples/park-scene.json'))"
```

মূল নিয়ম:
- অবস্থান (`x`, `y`) ক্যানভাসের ভগ্নাংশ (0–1) — তাই একই scene 9:16, 1:1, 16:9 সবে চলে।
- `depth`: 1 = মূল চরিত্রের সমতল, বড় = দূরে (ধীরে নড়ে), 1-এর কম = ক্যামেরার কাছে।
- নিজের আঁকা মুখ থাকলে `mouths: {"rest": "m0.png", "open": "m1.png", "wide": "m2.png", "round": "m3.png"}` দিন;
  না থাকলে `mouth: {x, y, width}` দিলে টুল নিজেই মুখ আঁকে (`cover: "#ত্বকের রং"` দিলে ছবির আগের মুখ ঢেকে দেয়)।
- হাত/মাথা আলাদা PNG হলে `parent` + `anchor` দিয়ে জোড়া লাগান — হাত `wave`, মাথা `nod` ইত্যাদি।

## ৬. Environment variables

| নাম | কাজ |
|---|---|
| `MOTIONVOICE_OUTPUT` | আউটপুট ফোল্ডার |
| `GEMINI_API_KEY` | gemini ভয়েসের জন্য |
| `MOTIONVOICE_DEFAULT_VOICE` | ডিফল্ট edge ভয়েস (`bn-BD-NabanitaNeural`) |
| `MOTIONVOICE_PIPER_DIR` | piper `.onnx` ভয়েসের ফোল্ডার |
| `MOTIONVOICE_FONT` | ডিফল্ট ফন্ট ফাইল |
| `MOTIONVOICE_WORKERS` | রেন্ডারে কয়টা CPU কোর ব্যবহার হবে |

---

### English summary
A single MCP server (stdio or streamable HTTP) that gives any AI client free TTS (Edge neural voices incl. Bangla, Gemini TTS,
offline Piper), voice effects, multi-speaker dialogue, language-independent lip-sync, a 2D/2.5D layered scene renderer
(parallax camera, depth of field, puppet rigs, motion presets, keyframes, spline paths, particles, captions shaped
correctly for Bangla), photo-to-2.5D parallax, video finishing (music ducking, subtitles, platform sizes, transitions)
and prompt builders for AI video generators. Install with `pip install -e .`, run `motion-voice-mcp`.
