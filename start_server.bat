@echo off
cd /d "%~dp0"
echo Starting SNOWLINE local LLM bridge...
python serve.py
if errorlevel 1 (
  echo.
  echo [ERROR] Failed to start. Make sure Python 3 is installed and on PATH.
  pause
)
