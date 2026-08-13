"""Push-to-talk capture + playback. Never open-mic.

The mic is only live between two explicit user actions (press Enter to start,
press Enter to stop). That satisfies the 'push to talk, not open mic' constraint
without needing global key-hold hooks that break in a locked-down venue.

If TEXT_MODE is on, or audio hardware/libs are missing, everything degrades to
typed I/O so the interrogation + extraction + validation loop still runs.
"""
import io
import os
import tempfile
import threading
import wave

from . import config

try:
    import sounddevice as sd  # noqa: F401
    import numpy as np
    _AUDIO_OK = True
except Exception:  # noqa: BLE001
    _AUDIO_OK = False

_SR = 16000


def audio_available() -> bool:
    return _AUDIO_OK and not config.TEXT_MODE


def record_push_to_talk() -> bytes:
    """Record from press-Enter to press-Enter. Returns WAV bytes."""
    if not audio_available():
        raise RuntimeError("audio unavailable; use text mode")

    input("   [push-to-talk] press Enter to START, then Enter again to STOP…")
    frames = []
    stop = threading.Event()

    def _cb(indata, *_):
        frames.append(indata.copy())

    stream = sd.InputStream(samplerate=_SR, channels=1, dtype="int16", callback=_cb)
    with stream:
        threading.Thread(target=lambda: (input(), stop.set()), daemon=True).start()
        while not stop.is_set():
            sd.sleep(50)

    if not frames:
        return b""
    audio = np.concatenate(frames, axis=0)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(_SR)
        w.writeframes(audio.tobytes())
    return buf.getvalue()


def play_mp3(audio_bytes: bytes):
    """Best-effort playback of MP3 bytes via whatever player exists."""
    if not audio_bytes or config.TEXT_MODE:
        return
    path = tempfile.mktemp(suffix=".mp3")
    with open(path, "wb") as f:
        f.write(audio_bytes)
    for player in ("ffplay -autoexit -nodisp -loglevel quiet",
                   "afplay", "mpg123 -q", "cvlc --play-and-exit -q"):
        if os.system(f"{player.split()[0]} -version >/dev/null 2>&1") == 0 or \
           os.system(f"command -v {player.split()[0]} >/dev/null 2>&1") == 0:
            os.system(f"{player} {path} >/dev/null 2>&1")
            break
