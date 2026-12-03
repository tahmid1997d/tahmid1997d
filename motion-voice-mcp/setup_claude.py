"""Adds motion-voice to the Claude Desktop config (Windows / macOS / Linux). Safe to run again."""
import json, os, sys, platform
from pathlib import Path

if platform.system() == "Windows":
    cfg = Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json"
elif platform.system() == "Darwin":
    cfg = Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"
else:
    cfg = Path.home() / ".config/Claude/claude_desktop_config.json"

cfg.parent.mkdir(parents=True, exist_ok=True)
data = {}
if cfg.exists():
    try:
        data = json.loads(cfg.read_text(encoding="utf-8") or "{}")
    except Exception:
        cfg.with_suffix(".backup.json").write_text(cfg.read_text(encoding="utf-8"), encoding="utf-8")
        data = {}
out = Path.home() / "Videos" / "motionvoice" if platform.system() == "Windows" else Path.home() / "motionvoice-output"
entry = {"command": sys.executable, "args": ["-m", "motionvoice.server"], "env": {"MOTIONVOICE_OUTPUT": str(out)}}
key = input("Gemini API key (optional, just press Enter to skip): ").strip() if sys.stdin.isatty() else ""
if key:
    entry["env"]["GEMINI_API_KEY"] = key
data.setdefault("mcpServers", {})["motion-voice"] = entry
cfg.write_text(json.dumps(data, indent=2), encoding="utf-8")
print("\nOK! Claude Desktop config updated:", cfg)
print("Output folder:", out)
print("Now fully quit Claude Desktop (system tray -> Quit) and open it again.")
