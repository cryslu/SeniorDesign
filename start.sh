#!/bin/bash
# Startup script for the Interview Practice application

cd "$(dirname "$0")"

echo "Starting Interview Practice application..."
echo ""

# Activate virtual environment
source .venv/bin/activate

# Generate audio files if they don't exist
if [ ! -d "questions/audio" ] || [ -z "$(find questions/audio -type f 2>/dev/null)" ]; then
    echo "Generating question audio files (first time only)..."
    python generate_audio.py
    echo ""
fi

# Start the server
echo "Starting server on http://127.0.0.1:8000"
echo "Press Ctrl+C to stop the server"
echo ""

uvicorn app:app --host 127.0.0.1 --port 8000
