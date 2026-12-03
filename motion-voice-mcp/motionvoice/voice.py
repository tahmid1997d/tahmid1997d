"""Text-to-speech with free / cheap providers, voice effects and multi-character dialogue.

Providers
---------
edge    Microsoft Edge neural voices. Free, no key, 400+ voices incl. Bengali
        (bn-BD-NabanitaNeural, bn-BD-PradeepNeural, bn-IN-TanishaaNeural, bn-IN-BashkarNeural).
gemini  Google Gemini TTS. Very expressive, takes style directions ("say it excitedly").
        Needs GEMINI_API_KEY (free tier at aistudio.google.com).
piper   Fully offline neural TTS. Needs a downloaded .onnx voice (MOTIONVOICE_PIPER_DIR).
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
import wave
from functools import lru_cache
from pathlib import Path

from .util import need_ffmpeg, out_path, probe_duration, run_ffmpeg

DEFAULT_EDGE_VOICE = os.environ.get("MOTIONVOICE_DEFAULT_VOICE", "bn-BD-NabanitaNeural")
GEMINI_MODEL = os.environ.get("MOTIONVOICE_GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")

GEMINI_VOICES = {
    "Zephyr": "bright", "Puck": "upbeat", "Charon": "informative", "Kore": "firm",
    "Fenrir": "excitable", "Leda": "youthful", "Orus": "firm", "Aoede": "breezy",
    "Callirrhoe": "easy-going", "Autonoe": "bright", "Enceladus": "breathy", "Iapetus": "clear",
    "Umbriel": "easy-going", "Algieba": "smooth", "Despina": "smooth", "Erinome": "clear",
    "Algenib": "gravelly", "Rasalgethi": "informative", "Laomedeia": "upbeat", "Achernar": "soft",
    "Alnilam": "firm", "Schedar": "even", "Gacrux": "mature", "Pulcherrima": "forward",
    "Achird": "friendly", "Zubenelgenubi": "casual", "Vindemiatrix": "gentle",
    "Sadachbia": "lively", "Sadaltager": "knowledgeable", "Sulafat": "warm",
}

# Character / effect presets (pitch in semitones, speed multiplier, extra ffmpeg filters)
EFFECTS: dict[str, dict] = {
    "none": {},
    "cartoon": {"pitch": 5, "speed": 1.08},
    "chipmunk": {"pitch": 9, "speed": 1.15},
    "child": {"pitch": 4, "speed": 1.05},
    "deep": {"pitch": -5, "speed": 0.95},
    "giant": {"pitch": -8, "speed": 0.85, "filters": "aecho=0.8:0.7:60:0.3"},
    "monster": {"pitch": -9, "speed": 0.9, "filters": "aecho=0.8:0.85:40|80:0.4|0.3,acrusher=bits=10:mix=0.3"},
    "old": {"pitch": -2, "speed": 0.9, "filters": "vibrato=f=5.5:d=0.25"},
    "robot": {"filters": "afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75,aecho=0.8:0.6:12:0.4"},
    "alien": {"pitch": 3, "filters": "vibrato=f=9:d=0.5,aecho=0.8:0.6:30:0.4"},
    "radio": {"filters": "highpass=f=300,lowpass=f=3400,acompressor=threshold=-20dB:ratio=6,volume=1.4"},
    "phone": {"filters": "highpass=f=400,lowpass=f=3000,acrusher=bits=12:mix=0.2"},
    "echo": {"filters": "aecho=0.8:0.8:300:0.35"},
    "cave": {"filters": "aecho=0.8:0.9:500|900:0.4|0.25"},
    "hall": {"filters": "aecho=0.8:0.88:60|120|180:0.4|0.3|0.2"},
    "ghost": {"pitch": 2, "speed": 0.92, "filters": "aecho=0.8:0.9:700:0.5,vibrato=f=3:d=0.3"},
    "narrator": {"pitch": -1, "speed": 0.96, "filters": "acompressor=threshold=-18dB:ratio=3,bass=g=3"},
}


# ---------------------------------------------------------------- edge
@lru_cache(maxsize=1)
def _edge_voice_list() -> list[dict]:
    import edge_tts
    return asyncio.run(edge_tts.list_voices())


def list_voices(provider: str = "edge", language: str = "") -> list[dict]:
    language = language.lower()
    if provider == "gemini":
        return [{"name": k, "style": v, "languages": "multilingual (24+ incl. bn)"} for k, v in GEMINI_VOICES.items()]
    if provider == "piper":
        d = Path(os.environ.get("MOTIONVOICE_PIPER_DIR", Path.home() / "piper-voices")).expanduser()
        return [{"name": p.stem, "path": str(p)} for p in sorted(d.glob("**/*.onnx"))] if d.exists() else []
    voices = _edge_voice_list()
    res = []
    for v in voices:
        if language and not v["Locale"].lower().startswith(language) and language not in v["FriendlyName"].lower():
            continue
        res.append({
            "name": v["ShortName"], "gender": v["Gender"], "locale": v["Locale"],
            "personality": ", ".join(v.get("VoiceTag", {}).get("VoicePersonalities", []) or []),
        })
    return res


def _pct(x: float) -> str:
    return f"{'+' if x >= 0 else ''}{int(round(x))}%"


def _edge_tts(text: str, voice: str, rate: float, pitch_hz: int, volume: float, mp3: Path) -> list[dict]:
    import edge_tts

    async def go():
        comm = edge_tts.Communicate(
            text, voice or DEFAULT_EDGE_VOICE,
            rate=_pct((rate - 1) * 100), pitch=f"{'+' if pitch_hz >= 0 else ''}{pitch_hz}Hz",
            volume=_pct((volume - 1) * 100), boundary="WordBoundary",
        )
        words = []
        with open(mp3, "wb") as f:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                    s = chunk["offset"] / 1e7
                    words.append({"text": chunk["text"], "start": round(s, 3), "end": round(s + chunk["duration"] / 1e7, 3)})
        return words

    return asyncio.run(go())


# ---------------------------------------------------------------- gemini
def _gemini_tts(text: str, voice: str, style: str, speakers: list[dict] | None, wav: Path) -> None:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY (free key: https://aistudio.google.com/apikey) to use provider=gemini.")
    prompt = f"{style.strip()}:\n{text}" if style else text
    speech: dict
    if speakers:
        speech = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": s["speaker"], "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": s["voice"]}}} for s in speakers
        ]}}
    else:
        speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice or "Kore"}}}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech},
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini TTS error {e.code}: {e.read().decode()[:500]}") from e
    try:
        b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Gemini TTS returned no audio: {json.dumps(data)[:500]}") from e
    pcm = base64.b64decode(b64)
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)


# ---------------------------------------------------------------- piper
def _piper_tts(text: str, voice: str, rate: float, wav: Path) -> None:
    model = Path(voice).expanduser()
    if not model.exists():
        hits = [v["path"] for v in list_voices("piper") if v["name"] == voice]
        if not hits:
            raise RuntimeError(f"Piper voice '{voice}' not found. Put .onnx files in MOTIONVOICE_PIPER_DIR "
                               "(download: python -m piper.download_voices en_US-lessac-medium).")
        model = Path(hits[0])
    cmd = ["python", "-m", "piper", "-m", str(model), "-f", str(wav), "--length-scale", str(round(1 / max(rate, 0.1), 3))]
    if shutil.which("piper"):
        cmd = ["piper", "-m", str(model), "-f", str(wav), "--length-scale", str(round(1 / max(rate, 0.1), 3))]
    r = subprocess.run(cmd, input=text, capture_output=True, text=True)
    if r.returncode != 0 or not wav.exists():
        raise RuntimeError("piper failed: " + r.stderr[-800:])


# ---------------------------------------------------------------- effects
@lru_cache(maxsize=1)
def _has_rubberband() -> bool:
    try:
        r = subprocess.run([need_ffmpeg(), "-hide_banner", "-filters"], capture_output=True, text=True)
        return " rubberband " in r.stdout
    except Exception:
        return False


def _atempo_chain(x: float) -> list[str]:
    parts = []
    while x > 2.0:
        parts.append("atempo=2.0")
        x /= 2.0
    while x < 0.5:
        parts.append("atempo=0.5")
        x /= 0.5
    parts.append(f"atempo={x:.4f}")
    return parts


def effect_filter(effect: str = "none", pitch: float = 0.0, speed: float = 1.0, extra: str = "",
                  normalize: bool = True) -> str:
    preset = EFFECTS.get(effect, {}) if effect else {}
    if effect and effect not in EFFECTS:
        raise ValueError(f"unknown effect '{effect}'. Options: {', '.join(EFFECTS)}")
    p = pitch + preset.get("pitch", 0)
    s = speed * preset.get("speed", 1.0)
    chain: list[str] = []
    if abs(p) > 0.01:
        ratio = 2 ** (p / 12)
        if _has_rubberband():
            chain.append(f"rubberband=pitch={ratio:.5f}:formant=preserved" if abs(p) < 4 else f"rubberband=pitch={ratio:.5f}")
        else:
            chain += [f"asetrate=44100*{ratio:.5f}", "aresample=44100", *_atempo_chain(1 / ratio)]
    if abs(s - 1) > 0.005:
        chain += _atempo_chain(s)
    if preset.get("filters"):
        chain.append(preset["filters"])
    if extra:
        chain.append(extra)
    if normalize:
        chain.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    return ",".join(chain) or "anull"


def apply_effect(src: str | Path, effect: str = "none", pitch: float = 0.0, speed: float = 1.0,
                 extra_filters: str = "", output: str | None = None, fmt: str = "mp3") -> Path:
    dst = out_path("fx", fmt, output)
    af = effect_filter(effect, pitch, speed, extra_filters)
    run_ffmpeg(["-i", str(src), "-af", f"aresample=44100,{af}", "-ar", "44100", "-ac", "1", str(dst)])
    return dst


# ---------------------------------------------------------------- main entry
def synthesize(text: str, provider: str = "edge", voice: str = "", style: str = "", rate: float = 1.0,
               pitch_hz: int = 0, volume: float = 1.0, effect: str = "none", pitch_semitones: float = 0.0,
               output: str | None = None, fmt: str = "mp3", subtitles: bool = True) -> dict:
    """Generate speech. Returns {audio, duration, words, srt}."""
    if not text.strip():
        raise ValueError("text is empty")
    raw = out_path("raw", "wav")
    words: list[dict] = []
    if provider == "edge":
        raw = raw.with_suffix(".mp3")
        words = _edge_tts(text, voice or DEFAULT_EDGE_VOICE, rate, pitch_hz, volume, raw)
        speed = 1.0
    elif provider == "gemini":
        _gemini_tts(text, voice, style, None, raw)
        speed = rate
    elif provider == "piper":
        _piper_tts(text, voice, rate, raw)
        speed = 1.0
    else:
        raise ValueError("provider must be edge, gemini or piper")

    dst = out_path("voice", fmt, output)
    af = effect_filter(effect, pitch_semitones, speed)
    run_ffmpeg(["-i", str(raw), "-af", f"aresample=44100,{af}", "-ar", "44100", "-ac", "1", str(dst)])
    raw.unlink(missing_ok=True)
    dur = probe_duration(dst)

    # Rescale word timings if an effect changed the tempo
    total_speed = speed * EFFECTS.get(effect or "none", {}).get("speed", 1.0)
    if words and abs(total_speed - 1) > 0.005:
        words = [{**w, "start": round(w["start"] / total_speed, 3), "end": round(w["end"] / total_speed, 3)} for w in words]
    if not words:
        words = estimate_word_timings(text, dur)

    res = {"audio": str(dst), "duration": round(dur, 3), "provider": provider,
           "voice": voice or (DEFAULT_EDGE_VOICE if provider == "edge" else "Kore"), "words": words}
    if subtitles:
        srt = dst.with_suffix(".srt")
        srt.write_text(words_to_srt(words), encoding="utf-8")
        res["srt"] = str(srt)
    return res


def estimate_word_timings(text: str, duration: float) -> list[dict]:
    toks = text.split()
    if not toks:
        return []
    weights = [max(len(t), 1) + 2 for t in toks]
    tot = sum(weights)
    t, out = 0.05, []
    span = max(duration - 0.1, 0.1)
    for tok, w in zip(toks, weights):
        d = span * w / tot
        out.append({"text": tok, "start": round(t, 3), "end": round(t + d * 0.9, 3)})
        t += d
    return out


def _ts(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def words_to_srt(words: list[dict], max_words: int = 6, max_gap: float = 0.6) -> str:
    groups, cur = [], []
    for w in words:
        if cur and (len(cur) >= max_words or w["start"] - cur[-1]["end"] > max_gap or cur[-1]["text"][-1:] in "।.!?,"):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    lines = []
    for i, g in enumerate(groups, 1):
        lines.append(f"{i}\n{_ts(g[0]['start'])} --> {_ts(g[-1]['end'] + 0.15)}\n{' '.join(x['text'] for x in g)}\n")
    return "\n".join(lines)


def dialogue(lines: list[dict], gap: float = 0.35, output: str | None = None, fmt: str = "mp3") -> dict:
    """Render a multi-character script into one track.

    Each line: {speaker, text, provider?, voice?, style?, effect?, rate?, pitch_semitones?, pause_after?}
    Returns the mixed audio plus a timeline of who speaks when (for lip-sync of each character).
    """
    parts, timeline, all_words, t = [], [], [], 0.0
    for i, ln in enumerate(lines):
        r = synthesize(
            ln["text"], provider=ln.get("provider", "edge"), voice=ln.get("voice", ""), style=ln.get("style", ""),
            rate=float(ln.get("rate", 1.0)), effect=ln.get("effect", "none"),
            pitch_semitones=float(ln.get("pitch_semitones", 0)), fmt="wav", subtitles=False,
        )
        parts.append(r["audio"])
        timeline.append({"index": i, "speaker": ln.get("speaker", f"S{i+1}"), "text": ln["text"],
                         "start": round(t, 3), "end": round(t + r["duration"], 3)})
        all_words += [{**w, "start": round(w["start"] + t, 3), "end": round(w["end"] + t, 3)} for w in r["words"]]
        t += r["duration"] + float(ln.get("pause_after", gap))

    dst = out_path("dialogue", fmt, output)
    inputs, filt = [], []
    for i, (p, seg) in enumerate(zip(parts, timeline)):
        inputs += ["-i", p]
        filt.append(f"[{i}:a]adelay={int(seg['start']*1000)}:all=1[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(parts)))
    filt.append(f"{mix}amix=inputs={len(parts)}:normalize=0:duration=longest,apad=pad_dur=0.3[out]")
    run_ffmpeg([*inputs, "-filter_complex", ";".join(filt), "-map", "[out]", "-ar", "44100", "-ac", "1", str(dst)])
    for p in parts:
        Path(p).unlink(missing_ok=True)
    srt = dst.with_suffix(".srt")
    srt.write_text(words_to_srt(all_words), encoding="utf-8")
    tl = dst.with_suffix(".timeline.json")
    tl.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"audio": str(dst), "duration": round(probe_duration(dst), 3), "timeline": timeline,
            "timeline_json": str(tl), "srt": str(srt), "words": all_words}
