# Successor — voice + interview layer

Owns everything voice and everything interview. Does **not** touch retrieval,
schema, or frontend — those sit behind `successor_voice/contracts.py`
(`KnowledgeStore`) and are supplied by the teammate around 1:55.

## The four things this layer does

1. **Interrogator interview agent** (`interview_agent.py`) — reads coverage gaps,
   locks onto the highest-priority uncaptured fault class, asks pointed
   questions, pushes back when an answer lacks decision criteria, always probes
   the failure branch, can interject mid-answer, and refuses to mark a class
   captured until it has **steps + decision criteria + at least one branch**.
2. **Structured extraction** (`extraction.py`) — conversation → `ProcedureDoc`
   with `steps[]`, `decision_criteria`, `branches[]`, `source_engineer`,
   `confidence`.
3. **Validator gate** (`validator.py`) — a **second** model on OpenRouter reviews
   each procedure for completeness + safety. On disagreement the class goes back
   to `knowledge_gaps` and gets re-asked next session. `validator_verdict` is
   stored on the doc.
4. **Deployment voice** (`deployment_voice.py` + `consent.py`) — answers in the
   cloned engineer's voice with spoken attribution
   (*"Ray, captured March 2024, this worked seven of eight times."*), gated by a
   consent record. Revocation **mutes the voice but keeps the text**.

## Run it (no mic needed)

```bash
pip install -r requirements.txt
cp .env.example .env      # fill in OPENROUTER_API_KEY (+ ELEVENLABS_* for voice)

TEXT_MODE=true python run_interview.py   # interrogation → extraction → gate
TEXT_MODE=true python run_answer.py      # cloned-voice answer + revocation
```

With `ELEVENLABS_API_KEY` set and `TEXT_MODE=false`, `run_interview.py`
prewarms the connection, pre-caches the scripted demo lines, and uses
push-to-talk (press Enter to start/stop — never open mic).

## The contract seam (reconcile before 1:55)

⚠️ The real contract block was never pasted, so the shapes in `contracts.py`
are **provisional**. My layer only ever calls `KnowledgeStore`:
`get_coverage()`, `upsert_procedure()`, `mark_knowledge_gap()`,
`get_procedure()`. When the teammate's seed lands, either point
`MockKnowledgeStore` at his module or have him implement `KnowledgeStore`.
Nothing else in the voice layer changes.

## Offline logic check

```bash
python smoke_test.py     # verifies interrogation + gate + consent logic, no network
```

## Constraints honored

- Never clones a real named non-consenting person (stock or consented teammate).
- Prewarm + TTS cache for scripted lines (bad wifi / loud room).
- Push-to-talk, not open mic.
- Touches no retrieval / schema / frontend files.
