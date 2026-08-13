"""Push-to-talk capture + playback. Never open-mic.

The mic is only live between two explicit user actions (press Enter to start,
press Enter to stop). That satisfies the 'push to talk, not open mic' constraint
without needing global key-hold hooks that break in a locked-down venue.

If TEXT_MODE is on, or audio hardware/libs are missing, everything degrades to
typed I/O so the interrogation + extraction + validation loop still runs.
"""
import io
import os
import shutil
import subprocess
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


def play_file(path: str) -> bool:
    """Play an audio file (mp3 or wav). Returns True if a player actually ran.

    Windows has none of ffplay/afplay/mpg123/cvlc by default, and the old
    os.system() calls used POSIX shell syntax ('>/dev/null', 'command -v'),
    which on Windows printed 'The system cannot find the path specified.' for
    every attempt and played nothing. Windows now goes through the Media Player
    COM object, which is present on a stock install.
    """
    if not path or not os.path.exists(path) or config.TEXT_MODE:
        return False

    if os.name == "nt":
        ps = (
            "$ErrorActionPreference='Stop';"
            "$p=New-Object -ComObject WMPlayer.OCX;"
            f"$p.URL='{path}';"
            "$p.controls.play();"
            # wait for the media to report a duration, then sleep it out
            "$n=0; while($p.currentMedia.duration -eq 0 -and $n -lt 60){Start-Sleep -m 50; $n++};"
            "Start-Sleep -Milliseconds ([int]($p.currentMedia.duration*1000)+250);"
            "$p.controls.stop();$p.close()"
        )
        try:
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=120)
            return True
        except Exception:  # noqa: BLE001 — playback is never allowed to break the demo
            return False

    for player in (["ffplay", "-autoexit", "-nodisp", "-loglevel", "quiet"],
                   ["afplay"], ["mpg123", "-q"], ["cvlc", "--play-and-exit", "-q"],
                   ["aplay", "-q"]):
        if shutil.which(player[0]):
            try:
                subprocess.run(player + [path], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=120)
                return True
            except Exception:  # noqa: BLE001
                return False
    return False


def play_mp3(audio_bytes: bytes) -> bool:
    """Best-effort playback of MP3 bytes."""
    if not audio_bytes or config.TEXT_MODE:
        return False
    path = os.path.join(tempfile.gettempdir(), f"successor_{os.getpid()}_{id(audio_bytes)}.mp3")
    with open(path, "wb") as f:
        f.write(audio_bytes)
    try:
        return play_file(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
