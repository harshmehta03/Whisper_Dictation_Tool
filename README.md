#  Whisper Dictation

A local voice dictation tool powered by **faster-whisper** for fast, 
offline speech-to-text with system-level text injection.

## Features
- Real-time transcription using faster-whisper
- Hotkey-triggered recording
- Auto-pastes transcribed text into any active window
- Fully offline — no API costs

## Tech Stack
- Python, faster-whisper, pyperclip / xdotool / win32api

## Setup
```bash
pip install -r requirements.txt
python main.py
```

## Instructions 
- Run run.bat for the application
- In config.py, change MODEL_SIZE depending on your system.
