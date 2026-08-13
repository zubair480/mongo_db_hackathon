"""TASK 4 — pre-render EVERY line on the demo path, then prove the cache is hot.

Run ONCE while online. After this, run_demo.py must complete with wifi OFF.

Covers the three line sets that actually get spoken:
  1. demo_script.INTERVIEWER_LINES   -> interviewer voice   (run_demo beats)
  2. demo_lines.SCRIPTED_LINES       -> interviewer voice   (interview path)
  3. the DEPLOYMENT line             -> engineer voice
     This is the one the old precache() missed. deployment_voice.deliver()
     synthesizes attribution + " " + answer as ONE string, so the cache key is
     that whole concatenation. Caching DEPLOY_ANSWER alone would still miss.

  python precache_demo.py
"""
import os
import time

from successor_voice import config, demo_lines, demo_script as ds
from successor_voice import elevenlabs_client as el
from successor_voice import deployment_voice as dv


def deployment_spoken_line() -> str:
    """The exact string dv.deliver() will synthesize on stage."""
    attribution = dv.build_attribution(
        ds.CAPTURED_DOC.get("source_engineer"),
        ds.CAPTURED_DOC.get("captured_at"),
        ds.CAPTURED_DOC.get("success_rate"),
    )
    return f"{attribution} {ds.DEPLOY_ANSWER}"


def main():
    iv, ev = config.INTERVIEWER_VOICE_ID, config.ENGINEER_VOICE_ID
    if not iv or not ev:
        raise SystemExit("[stop] set INTERVIEWER_VOICE_ID and ENGINEER_VOICE_ID in .env")

    deploy = deployment_spoken_line()
    jobs = ([(t, iv, "interviewer") for t in ds.INTERVIEWER_LINES]
            + [(t, iv, "interviewer") for t in demo_lines.SCRIPTED_LINES]
            + [(deploy, ev, "engineer")])

    chars = sum(len(t) for t, _, _ in jobs)
    print(f"[precache] {len(jobs)} lines, {chars} characters\n")

    el.prewarm([iv, ev])

    ok = 0
    for text, voice, who in jobs:
        t0 = time.perf_counter()
        try:
            el.synthesize(text, voice)
            ok += 1
            print(f"  ok  [{who:<11}] {(time.perf_counter()-t0)*1000:6.0f} ms  {text[:58]!r}")
        except Exception as e:
            print(f"  FAIL[{who:<11}] {type(e).__name__}: {e}  {text[:40]!r}")

    print(f"\n[precache] {ok}/{len(jobs)} cached")

    # --- prove the deployment line (the "Chen" one) is really keyed right ---
    print("\n=== deployment line baked into cache ===")
    print(f'  "{deploy}"')
    print(f"  contains 'Chen': {'Chen' in deploy}")

    # --- clean cache-hit timing: every line, disk only ---
    print("\n=== clean cache-HIT timing (no network) ===")
    t0 = time.perf_counter()
    for text, voice, _ in jobs:
        el.synthesize(text, voice)
    dt = (time.perf_counter() - t0) * 1000
    print(f"  {len(jobs)} lines served in {dt:.1f} ms  ({dt/len(jobs):.1f} ms/line)")

    d = config.CACHE_DIR
    files = [f for f in os.listdir(d)] if os.path.isdir(d) else []
    size = sum(os.path.getsize(os.path.join(d, f)) for f in files)
    print(f"\n[cache] {d}/  {len(files)} files, {size/1024:.0f} KB")


if __name__ == "__main__":
    main()
