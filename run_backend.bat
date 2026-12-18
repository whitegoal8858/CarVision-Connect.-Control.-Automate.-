@echo off
echo ========================================================
echo       Starting ASIS 1 Backend (FastAPI + Gemini)
echo ========================================================
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
pause
