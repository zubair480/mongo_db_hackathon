"""ElevenLabs: STT (Scribe), TTS (incl. cloned voice), prewarm + TTS cache.

Venue reality: bad wifi, loud room. So:
  - prewarm() opens the TLS/HTTP2 connection and warms a tiny TTS at startup
  - synthesize() caches every clip by (voice_id, model, text) hash to disk,
    so scripted demo lines play instantly and offline-ish after first fetch
"""
import hashlib
import os
import requests

from . import config

_BASE = "https://api.elevenlabs.io/v1"
_session = requests.Session()


def _headers(json_body=True):
    key = config.require("ELEVENLABS_API_KEY", config.ELEVENLABS_API_KEY)
    h = {"xi-api-key": key}
    if json_body:
        h["Content-Type"] = "application/json"
    return h


def _cache_path(voice_id: str, model: str, text: str) -> str:
    os.makedirs(config.CACHE_DIR, exist_ok=True)
    digest = hashlib.sha256(f"{voice_id}|{model}|{text}".encode()).hexdigest()[:20]
    return os.path.join(config.CACHE_DIR, f"{digest}.mp3")


def synthesize(text: str, voice_id: str, model: str = None, use_cache: bool = True) -> bytes:
    """Return MP3 audio bytes for text in the given voice. Cached to disk."""
    model = model or config.ELEVENLABS_TTS_MODEL
    path = _cache_path(voice_id, model, text)
    if use_cache and os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()

    url = f"{_BASE}/text-to-speech/{voice_id}"
    r = _session.post(
        url,
        headers=_headers(),
        json={
            "text": text,
            "model_id": model,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.8},
        },
        timeout=config.ELEVENLABS_TIMEOUT,  # hard timeout; caller falls back
    )
    r.raise_for_status()
    audio = r.content
    if use_cache:
        with open(path, "wb") as f:
            f.write(audio)
    return audio


def prewarm(voice_ids=None):
    """Open the connection early and warm the cache for a throwaway line.
    Call once at startup while the engineer is still getting settled."""
    voice_ids = [v for v in (voice_ids or [config.INTERVIEWER_VOICE_ID,
                                            config.ENGINEER_VOICE_ID]) if v]
    warmed = []
    for vid in voice_ids:
        try:
            synthesize("Connection check.", vid)
            warmed.append(vid)
        except Exception as e:  # noqa: BLE001 — prewarm is best-effort
            print(f"[prewarm] {vid[:8]}… failed: {e}")
    return warmed


def precache_lines(lines, voice_id):
    """Pre-generate scripted demo lines so they never hit the network on stage."""
    for line in lines:
        try:
            synthesize(line, voice_id)
        except Exception as e:  # noqa: BLE001
            print(f"[precache] failed for {line[:40]!r}: {e}")


def transcribe(audio_bytes: bytes, filename: str = "clip.wav",
               content_type: str = None) -> str:
    """Speech-to-text via ElevenLabs Scribe.

    content_type matters: the browser's MediaRecorder produces webm/opus, not
    wav, and mislabelling it makes Scribe reject the upload.
    """
    if content_type is None:
        ext = os.path.splitext(filename)[1].lower()
        content_type = {".webm": "audio/webm", ".mp3": "audio/mpeg",
                        ".m4a": "audio/mp4", ".ogg": "audio/ogg",
                        ".wav": "audio/wav"}.get(ext, "audio/wav")
    url = f"{_BASE}/speech-to-text"
    r = _session.post(
        url,
        headers=_headers(json_body=False),
        data={"model_id": config.ELEVENLABS_STT_MODEL},
        files={"file": (filename, audio_bytes, content_type)},
        timeout=config.ELEVENLABS_TIMEOUT,  # hard timeout; caller falls back
    )
    r.raise_for_status()
    return r.json().get("text", "").strip()
