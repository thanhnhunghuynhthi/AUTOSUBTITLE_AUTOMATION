@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto error
)
".venv\Scripts\python.exe" -c "import tkinter, watchdog, faster_whisper, imageio_ffmpeg" 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
)
".venv\Scripts\python.exe" app.py || goto error
exit /b 0
:error
echo Kiem tra Python, ket noi mang va huong dan trong README.md.
pause
exit /b 1
