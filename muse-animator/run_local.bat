@echo off
echo Installing required packages...
pip install -r requirements.txt
echo.
echo Starting Muse 2D/2.5D Animation Server on http://localhost:8000 ...
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
pause
