@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   Motion Voice MCP - Windows installer
echo ============================================
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo [1/4] Installing Python...
  winget install -e --id Python.Python.3.12 --source winget --accept-source-agreements --accept-package-agreements
  echo.
  echo Python installed. CLOSE this window and double-click install-windows.bat AGAIN.
  pause
  exit /b
) else (
  echo [1/4] Python found.
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [2/4] Installing ffmpeg...
  winget install -e --id Gyan.FFmpeg --source winget --accept-source-agreements --accept-package-agreements
) else (
  echo [2/4] ffmpeg found.
)
echo [3/4] Installing Motion Voice MCP...
python -m pip install --upgrade pip
python -m pip install -e .
if errorlevel 1 (
  echo Install failed. Take a screenshot of this window and send it.
  pause
  exit /b
)
echo [4/4] Connecting to Claude Desktop...
python setup_claude.py
echo.
echo DONE! If ffmpeg was just installed, restart your PC once.
pause
