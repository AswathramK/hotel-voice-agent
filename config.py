"""Reads settings.env."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / "settings.env")

def get(name, default=""):
    return (os.getenv(name) or default).strip()

SARVAM_API_KEY = get("SARVAM_API_KEY")
BRAIN = get("BRAIN", "local").lower()
LOCAL_MODEL = get("LOCAL_MODEL")
OLLAMA_URL = get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
SARVAM_MODEL = get("SARVAM_MODEL", "sarvam-105b-conversations")
STT_MODEL = get("STT_MODEL", "saaras:v4")
TTS_MODEL = get("TTS_MODEL", "bulbul:v3")
TTS_SPEAKER = get("TTS_SPEAKER", "kavitha")

# Sarvam pay-as-you-go prices, excl. GST, checked 31 Dec 2026
STT_RS_PER_MIN = 0.49
TTS_RS_PER_1000_CHARS = {"bulbul:v3": 3.00, "bulbul:v4-flash": 2.00}
