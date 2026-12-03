#!/bin/bash
cd "$(dirname "$0")"
echo "=== Motion Voice MCP - macOS installer ==="
if ! command -v brew >/dev/null; then
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)"
fi
command -v python3 >/dev/null || brew install python
command -v ffmpeg >/dev/null || brew install ffmpeg
python3 -m pip install --user -e . || python3 -m pip install --break-system-packages -e .
python3 setup_claude.py
echo "DONE! Quit Claude Desktop (Cmd+Q) and open it again."
read -p "Press Enter to close"
