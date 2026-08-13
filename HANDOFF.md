# Successor — Project Handoff

Paste this into a new Claude Cowork session to restore full context. Pair it
with the code zip (`successor_voice_layer.zip`).

## What we're building

**Successor** — captures a departing SMT (electronics assembly) process
engineer's *and technician's* troubleshooting knowledge via a voice interview,
stores it in MongoDB Atlas, and answers the next operator's workstation question
in the captured person's cloned voice.

Hackathon: MongoDB .Local Build Fest / Persistent Context Sprint (Pier 48, SF).
Theme being scored: **does captured memory change behavior?**

## How it works (two loops joined by memory)

1. **Capture (interview):** A voice agent *interrogates* the departing expert —
   picks the highest-priority knowledge gap, asks a pointed question, pushes back
   when answers lack decision criteria, always probes the failure branch, and
   refuses to mark a procedure captured until it has steps + decision criteria +
   at least one branch. A **second** AI model then validates for completeness and
   safety before it's deployable; on failure it goes back to the gap queue.
2. **Deployment (workstation):** Operator asks out loud → retrieval finds the
   procedure → answer spoken in the expert's cloned voice with attribution
   ("Ray, captured March 2024, worked seven of eight times"). Consent-gated:
   revocation mutes the voice but keeps the text.

**Theme proof / marquee moment:** when an operator asks something the system
can't answer, that failure becomes a prioritized gap. Next interview, the agent
says: *"Someone on Reflow 2 asked about this Tuesday and I couldn't answer —
walk me through it."*

## User base

Engineers **and technicians** (technicians hold mechanical tribal knowledge too
— feeders, nozzles, rails). Same interview/capture/voice pipeline; captured docs
carry `source_person` + `role`. Recruiters/plant managers are a *future* angle
(the coverage map = a workforce-risk dashboard) — mention in one closing line,
don't build it today.

## Build status

**Voice + interview layer (my half): built, 19/19 offline logic checks pass.**
- `interview_agent.py` — the interrogator (gap selection, pushback, branch
  probing, mid-answer interjection, capture gate)
- `extraction.py` — conversation → structured ProcedureDoc
- `validator.py` — 2nd-model completeness/safety gate on OpenRouter
- `deployment_voice.py` + `consent.py` — cloned-voice answers, attribution,
  revocation-mutes-voice-keeps-text
- `elevenlabs_client.py` — STT/TTS, connection prewarm, TTS cache
- `audio_io.py` — push-to-talk (never open mic)
- `contracts.py` — the `KnowledgeStore` seam + mock store

**Integration pass (in progress):** started HTTP client, field reconciliation,
timeout/fallback layer, offline fake backend.

## OPEN DECISIONS / BLOCKERS (resolve these first)

The real backend contract has `/interview/next_question` and `/interview/answer`
(the latter returns `captured` + `validator_verdict`). Three mismatches:

1. **BLOCKING — who owns the interview brain?** Those endpoints overlap with my
   interrogator + validator. Decide: does the backend call *my* modules behind
   those endpoints, or did the teammate build a parallel interview? If the
   latter, my layer becomes voice-only. This changes the whole integration.
2. **No write endpoints** for "store captured procedure" or "push rejected fault
   back to gaps with the validator's objection." Contract only creates gaps via
   `/query` failures. Need `POST /procedure` + gap-return, or capture happens
   server-side inside `/interview/answer` (see #1).
3. **Gap provenance missing.** `/coverage` gaps only return `{fault_class,
   priority}`. The marquee line needs `station`, `created_at`, and a
   "came from a failed query" flag. Backend must expose these.

## Data plan

Collect per fault: fault_class, observed symptom, decision criteria, ordered fix
steps, failure branches, safety note, source_person + role, success_rate, gap
provenance, one verbatim quote.

Seed data: use **IPC-A-610** defect class names as the taxonomy; mine vendor
troubleshooting guides (PCBCart, Altium, PCBSync) for ~15–20 realistic
symptom→cause→fix signatures. Public datasets are mostly AOI *images* — not what
we capture; skip them. The point: public data says what tombstoning *is*; only
Successor captures what *Ray checks first on machine 3*.

## Remaining plan (time-ordered)

- **Phase 1:** swap mock store → HTTP client, reconcile fields, run
  `smoke_test.py` against the LIVE backend (must run on the venue box — my
  sandbox can't reach it), confirm a procedure lands in Atlas.
- **Phase 2:** gap-provenance-ordered questions; the spoken "someone asked on
  Reflow 2" line; validator-objection-targeted followups; emit `gap_created` /
  `procedure_captured` on the websocket.
- **Phase 3 (non-negotiable):** DEMO_MODE with pre-recorded engineer audio +
  pre-cached TTS + hard timeouts and local fallbacks (test with wifi OFF);
  verify consent revocation mutes voice in <2s.
- **Technician component (~40 min):** `source_person`+`role`, a technician seed
  set, demo an answer sourced from the technician.

## 30-second pitch

"When a twenty-year process engineer retires, his troubleshooting instinct walks
out with him. Successor interviews him before he leaves — not a recording, an
interrogation — turns what he knows into procedures stored in MongoDB, and
answers the next operator's question in his own cloned voice. He's gone, and the
line runs anyway, because someone asked and got an answer."
