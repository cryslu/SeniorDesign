@echo off
REM Startup script for the Interview Practice application

cd /d "%~dp0"

echo Starting Interview Practice application...
echo.

REM Activate virtual environment
call .venv\Scripts\activate.bat

REM Generate audio files if they don't exist
if not exist "questions\audio" (
    echo Generating question audio files ^(first time only^)...
    python generate_audio.py
    echo.
)

REM Start the server
echo Starting server on http://127.0.0.1:8000
echo Press Ctrl+C to stop the server
echo.

uvicorn app:app --host 127.0.0.1 --port 8000
