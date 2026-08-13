"""Environment + model config. Copy .env.example -> .env and fill in."""
import os
from dotenv import load_dotenv

load_dotenv()

# --- Backend (teammate's FastAPI: retrieval, state machine, gap queue, WS) ---
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# --- Resilience: hard timeouts so a dead venue network never hangs the demo ---
OPENROUTER_TIMEOUT = float(os.getenv("OPENROUTER_TIMEOUT", "12"))
ELEVENLABS_TIMEOUT = float(os.getenv("ELEVENLABS_TIMEOUT", "8"))
BACKEND_TIMEOUT = float(os.getenv("BACKEND_TIMEOUT", "6"))

# --- Demo mode: fully scripted + offline. Pre-recorded engineer audio, cached
# TTS, pre-baked capture. Wifi can die and the on-stage narrative still runs. ---
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() in ("1", "true", "yes")

# --- OpenRouter (extractor + validator; two DIFFERENT models on purpose) ---
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
EXTRACTOR_MODEL = os.getenv("EXTRACTOR_MODEL", "anthropic/claude-3.5-sonnet")
VALIDATOR_MODEL = os.getenv("VALIDATOR_MODEL", "openai/gpt-4o")
INTERVIEWER_MODEL = os.getenv("INTERVIEWER_MODEL", "anthropic/claude-3.5-sonnet")

# --- ElevenLabs (STT + TTS + cloned voice) ---
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
# Interviewer's own voice (stock is fine — this one just asks questions).
INTERVIEWER_VOICE_ID = os.getenv("INTERVIEWER_VOICE_ID", "")
# The captured engineer's cloned voice (teammate consent or stock — never a
# real named non-consenting person). Used only for deployment answers.
ENGINEER_VOICE_ID = os.getenv("ENGINEER_VOICE_ID", "")
ELEVENLABS_STT_MODEL = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v1")
ELEVENLABS_TTS_MODEL = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_turbo_v2_5")

CACHE_DIR = os.getenv("CACHE_DIR", "cache_tts")

# When true, run with typed I/O instead of mic/speaker. Lets the whole
# interrogation + extraction + validation loop run with no audio hardware,
# e.g. in CI or a loud venue backstage. Voice paths still exercised via cache.
TEXT_MODE = os.getenv("TEXT_MODE", "false").lower() in ("1", "true", "yes")


def require(name: str, value: str) -> str:
    if not value:
        raise RuntimeError(
            f"Missing env var {name}. Copy .env.example to .env and fill it in."
        )
    return value
