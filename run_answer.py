"""Successor — deployment answer (CLI demo).

Shows the workstation side: a captured procedure delivered in the engineer's
cloned voice with spoken attribution, and the consent/revocation behavior.

NOTE: retrieval belongs to the teammate. Here we just hand deployment_voice a
procedure (from the mock store) as if retrieval had returned it, to demo the
voice + consent + attribution path end to end.

Run:
  TEXT_MODE=true python run_answer.py
"""
import datetime as dt

from successor_voice import config, deployment_voice as dv
from successor_voice import elevenlabs_client as el, audio_io
from successor_voice.consent import ConsentLedger
from successor_voice.contracts import ProcedureDoc, Step, Branch


def _today():
    return dt.date.today().strftime("%B %Y")


def demo_procedure():
    return ProcedureDoc(
        fault_class="tombstoning",
        title="Tombstoning on 0402 chip caps",
        equipment="line-3 reflow oven",
        steps=[Step(1, "Pull the reflow profile and check preheat ramp",
                    "ramp over ~2.5 C/sec on the small parts is the tell").__dict__,
               Step(2, "Compare paste volume L vs R pad on the failing part",
                    "uneven paste = one pad wets first and stands it up").__dict__],
        decision_criteria="only the 0402s stand up, larger parts fine -> thermal imbalance, not placement",
        branches=[Branch("if profile and paste both look correct",
                         "check for a draft / uneven airflow across that zone",
                         "airflow_imbalance").__dict__],
        source_engineer="ray",
        confidence=0.82,
        evidence_quote="nine times out of ten it's the ramp, not the placement head",
        success_rate="seven of eight times",
        captured_at="March 2024",
        status="deployable",
    )


def speak(ans, label):
    print(f"\n--- {label} ---")
    print(f"attribution: {ans.attribution}")
    print(f"text: {ans.text}")
    if ans.audio:
        print(f"audio: {len(ans.audio)} bytes (playing…)")
        audio_io.play_mp3(ans.audio)
    else:
        print(f"audio: MUTED ({ans.muted_reason}) — text still delivered")


def main():
    consent = ConsentLedger()
    consent.grant("ray", config.ENGINEER_VOICE_ID or "STOCK_VOICE",
                  scope="line-3 SMT troubleshooting answers only",
                  granted_at=_today())

    proc = demo_procedure()
    answer_text = ("Start at the reflow profile — check the preheat ramp on the "
                   "small parts before you touch the placement head.")

    # 1) consent active -> cloned voice + attribution
    speak(dv.deliver(answer_text, proc, consent), "consent ACTIVE")

    # 2) revoke -> voice muted, text preserved
    consent.revoke("ray", revoked_at=_today())
    speak(dv.deliver(answer_text, proc, consent), "consent REVOKED")


if __name__ == "__main__":
    main()
