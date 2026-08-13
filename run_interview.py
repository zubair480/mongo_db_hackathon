"""Successor — interview loop (CLI demo).

Ties the voice layer together:
  prewarm + precache -> pick highest-priority gap -> interrogate until the
  procedure has steps + decision criteria + a failure branch -> extract ->
  validator gate (2nd model) -> deployable or back to the gap queue.

Run:
  TEXT_MODE=true python run_interview.py       # no mic needed
  python run_interview.py                        # push-to-talk voice
"""
import datetime as dt

from successor_voice import config, interview_agent as ia, extraction, validator
from successor_voice import elevenlabs_client as el, audio_io
from successor_voice.contracts import MockKnowledgeStore
from successor_voice.consent import ConsentLedger
from successor_voice.demo_lines import SCRIPTED_LINES

MAX_TURNS_PER_CLASS = 8


def _today():
    return dt.date.today().strftime("%B %Y")


def _say(text, voice_id):
    print(f"\nINTERVIEWER: {text}")
    if config.ELEVENLABS_API_KEY and voice_id and not config.TEXT_MODE:
        try:
            audio_io.play_mp3(el.synthesize(text, voice_id))
        except Exception as e:  # noqa: BLE001
            print(f"  (tts skipped: {e})")


def _listen() -> str:
    if audio_io.audio_available() and config.ELEVENLABS_API_KEY:
        wav = audio_io.record_push_to_talk()
        text = el.transcribe(wav) if wav else ""
        print(f"ENGINEER: {text}")
        return text
    return input("ENGINEER (type): ").strip()


def interview_fault_class(gap, store, source_engineer, voice_id):
    print(f"\n===== capturing: {gap.title}  (priority {gap.priority}) =====")
    turns = []
    _say(ia.opening_question(gap), voice_id)

    for _ in range(MAX_TURNS_PER_CLASS):
        answer = _listen()
        if not answer:
            continue

        # mid-answer interjection: names an action with no criterion -> cut in
        interjection = ia.should_interject(answer)
        if interjection:
            _say(interjection, voice_id)
            follow = _listen()
            answer = f"{answer} {follow}".strip()

        turns.append({"role": "engineer", "text": answer})
        question, state, ready = ia.next_question(gap, turns)
        if ready:
            print("\n  [interviewer] procedure has steps + criteria + a branch — capturing.")
            doc = extraction.finalize(state, gap, source_engineer, _today())
            doc = validator.gate(doc, store)
            _report(doc)
            return doc
        turns.append({"role": "interviewer", "text": question})
        _say(question, voice_id)

    # ran out of turns without a complete procedure
    print("\n  [interviewer] not complete this session — sending back to gap queue.")
    state = extraction.extract_state(turns, gap)
    doc = extraction.finalize(state, gap, source_engineer, _today())
    doc = validator.gate(doc, store)  # will route to knowledge_gap
    _report(doc)
    return doc


def _report(doc):
    v = doc.validator_verdict or {}
    print(f"\n  STATUS: {doc.status.upper()}   confidence={doc.confidence}")
    print(f"  validator[{v.get('validator_model','?')}]: {v.get('verdict')} "
          f"(completeness {v.get('completeness')})")
    if v.get("safety_flags"):
        print(f"  SAFETY FLAGS: {v['safety_flags']}")
    if v.get("missing"):
        print(f"  still missing: {v['missing']}")


def main():
    store = MockKnowledgeStore()
    consent = ConsentLedger()
    source_engineer = "ray"

    # consent + attribution setup (never a real non-consenting person)
    consent.grant(source_engineer, config.ENGINEER_VOICE_ID or "STOCK_VOICE",
                  scope="line-3 SMT troubleshooting answers only",
                  granted_at=_today())

    # venue prep: warm the connection, pre-cache scripted demo lines
    if config.ELEVENLABS_API_KEY and not config.TEXT_MODE:
        print("[startup] prewarming ElevenLabs + caching demo lines…")
        el.prewarm()
        if config.INTERVIEWER_VOICE_ID:
            el.precache_lines(SCRIPTED_LINES, config.INTERVIEWER_VOICE_ID)

    voice_id = config.INTERVIEWER_VOICE_ID
    for gap in store.get_coverage():
        interview_fault_class(gap, store, source_engineer, voice_id)
        if input("\nnext fault class? [Y/n] ").strip().lower() == "n":
            break

    print("\n=== coverage remaining ===")
    for g in store.get_coverage():
        print(f"  - {g.title}: {g.reason_uncaptured}")


if __name__ == "__main__":
    main()
