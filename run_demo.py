"""Stage demo — DEMO_MODE, offline-safe.

Runs the full narrative with NO live mic and NO dependency on the network:
  1. scripted interrogation (provenance line -> pushback -> failure branch)
  2. procedure captured -> websocket event fires the coverage map
  3. deployment answer in the cloned voice, with attribution
  4. consent revoked live -> voice mutes in <2s, text survives

Interviewer lines play from pre-cached TTS; engineer lines from pre-recorded
files in demo_recordings/. Anything missing falls back to text. Turn wifi OFF
and run this — it must complete.

  DEMO_MODE=true python run_demo.py
  DEMO_MODE=true python run_demo.py --precache    # do this ONCE while online
"""
import os
import sys
import time

from successor_voice import config, demo_script as ds, events
from successor_voice import elevenlabs_client as el, audio_io
from successor_voice import deployment_voice as dv
from successor_voice.consent import ConsentLedger
from successor_voice.resilience import guard, Deadline


def precache():
    """Run ONCE while online: warm connection + cache every interviewer line."""
    print("[precache] warming + caching interviewer lines…")
    guard(lambda: el.prewarm(), None, label="prewarm")
    if config.INTERVIEWER_VOICE_ID:
        el.precache_lines(ds.INTERVIEWER_LINES, config.INTERVIEWER_VOICE_ID)
    print("[precache] done — safe to go offline now.")


def _play_interviewer(text):
    print(f"\nINTERVIEWER: {text}")
    if config.TEXT_MODE or not config.INTERVIEWER_VOICE_ID:
        return
    # cache-only: use_cache=True means offline hits disk; guard covers a miss
    audio = guard(lambda: el.synthesize(text, config.INTERVIEWER_VOICE_ID),
                  None, label="tts(interviewer)")
    if audio:
        audio_io.play_mp3(audio)


def _play_engineer(beat):
    print(f"ENGINEER (Ray): {beat['text']}")
    path = os.path.join(ds.RECORDINGS_DIR, beat.get("audio", ""))
    if os.path.exists(path) and not config.TEXT_MODE:
        # pre-recorded in a quiet room — no mic, no network
        os.system(f"(ffplay -autoexit -nodisp -loglevel quiet {path} "
                  f"|| afplay {path} || aplay -q {path}) >/dev/null 2>&1")
    elif not config.TEXT_MODE:
        print(f"   [no recording at {path} — using text fallback]")


def run():
    events.subscribe(lambda ev, p: print(f"   ▶ WS event: {ev} {p}"))
    consent = ConsentLedger()
    consent.grant("ray", config.ENGINEER_VOICE_ID or "STOCK_VOICE",
                  scope="line-3 SMT troubleshooting answers only",
                  granted_at="March 2024")

    print("\n========== CAPTURE ==========")
    for beat in ds.DEMO_BEATS:
        (_play_interviewer(beat["text"]) if beat["speaker"] == "interviewer"
         else _play_engineer(beat))
        time.sleep(0.4)

    # capture lands -> coverage map ticks
    events.publish("procedure_captured",
                   {"fault_class": ds.CAPTURED_DOC["fault_class"],
                    "source": "ray", "role": "engineer"})
    events.publish("coverage_changed", {"captured": "+1"})

    print("\n========== DEPLOYMENT ==========")
    print(f"OPERATOR: {ds.DEPLOY_QUESTION}")
    ans = dv.deliver(ds.DEPLOY_ANSWER, ds.CAPTURED_DOC, consent)
    print(f"SUCCESSOR (Ray's voice): {ans.text}")
    if ans.audio:
        audio_io.play_mp3(ans.audio)

    print("\n========== ETHICS: CONSENT REVOCATION ==========")
    d = Deadline()
    consent.revoke("ray", revoked_at="today")
    muted = dv.deliver(ds.DEPLOY_ANSWER, ds.CAPTURED_DOC, consent)
    took = d.elapsed()
    print(f"Ray revoked voice rights. Re-asking the same question…")
    print(f"SUCCESSOR: [VOICE MUTED — {muted.muted_reason}]")
    print(f"Text still delivered: {muted.text[:70]}…")
    print(f"Mute took {took*1000:.0f} ms (requirement: < 2000 ms) — "
          f"{'PASS' if took < 2.0 and muted.audio is None else 'FAIL'}")


if __name__ == "__main__":
    if "--precache" in sys.argv:
        precache()
    else:
        run()
