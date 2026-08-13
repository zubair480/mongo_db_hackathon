"""The interrogator.

The piece the ElevenLabs judges care about: agentic depth, not TTS. Every turn:
  1. lock onto the highest-priority gap (failed-operator-query gaps boosted)
  2. re-extract the partial procedure from the transcript so far
  3. find the single most important HOLE (missing step criteria / top-level
     decision criteria / failure branch)
  4. ask a pointed question aimed at that hole, quoting the engineer back
  5. can INTERJECT mid-answer when it hears an action with no criterion
  6. refuse to mark captured until steps + criteria + a branch exist

Phase 2 additions:
  - build_opening() speaks the provenance line for failed-query gaps:
    "Someone on Reflow 2 asked about this Tuesday and I couldn't answer..."
  - objection_probe() targets the validator's specific objection after a reject.

Phase 3: every LLM phrasing call is wrapped so a network death falls back to a
deterministic template question — the interview never stalls.

The DECISION of what to probe is deterministic here; the LLM only phrases it.
"""
from . import config
from .openrouter_client import chat
from .resilience import guard
from . import extraction

_PHRASE_SYSTEM = """You are a sharp senior process engineer running an exit \
interview with a departing colleague on an SMT line. Warm but relentless. One \
specific question at a time. Quote the engineer's own words back when you push. \
Never ask 'tell me about your job'. Under 40 words. Sound like a person."""

FIRST_STEP = "first_step"
STEP_CRITERIA = "step_criteria"
TOP_CRITERIA = "top_criteria"
FAILURE_BRANCH = "failure_branch"
DONE = "done"


# --------------------------------------------------------------------------
# gap selection — Phase 2: failed operator queries outrank stale taxonomy
# --------------------------------------------------------------------------
def effective_priority(gap) -> int:
    boost = 25 if getattr(gap, "source", "taxonomy") == "failed_query" else 0
    return gap.priority + boost


def pick_next_gap(gaps):
    """Highest effective priority. Returns None if nothing left."""
    return max(gaps, key=effective_priority) if gaps else None


def provenance_line(gap) -> str:
    """The one-sentence pitch. Empty for plain taxonomy gaps."""
    if getattr(gap, "source", "taxonomy") == "failed_query" and gap.station:
        when = f" on {gap.created_at}" if gap.created_at else ""
        return (f"Someone on {gap.station} asked about this{when} and I couldn't "
                f"answer. Walk me through it.")
    return ""


# --------------------------------------------------------------------------
# hole detection (deterministic)
# --------------------------------------------------------------------------
def _find_hole(state: dict):
    steps = state.get("steps") or []
    if not steps:
        return FIRST_STEP, {}
    for s in steps:
        if not (s.get("decision_criteria") or "").strip():
            return STEP_CRITERIA, {"action": s.get("action", "that step")}
    if not (state.get("decision_criteria") or "").strip():
        return TOP_CRITERIA, {}
    if not (state.get("branches") or []):
        return FAILURE_BRANCH, {"last_action": steps[-1].get("action", "that fix")}
    return DONE, {}


_PROBE_INTENT = {
    FIRST_STEP: "Ask what the very first thing they check is when this fault "
                "shows up, and what they're looking for.",
    STEP_CRITERIA: "They said to '{action}'. Push: what exactly are they looking "
                   "for there, and what would tell them it is NOT that?",
    TOP_CRITERIA: "Push on how they know it's THIS fault and not a look-alike — "
                  "what's the tell that rules the others out?",
    FAILURE_BRANCH: "They gave the fix ('{last_action}'). Ask what they do WHEN "
                    "that does not fix it — the next branch.",
}

# Deterministic fallback phrasing used when the LLM is unreachable.
_PROBE_TEMPLATE = {
    FIRST_STEP: "When you see this, what's the very first thing you check — and "
                "what are you looking for?",
    STEP_CRITERIA: "You said to {action}. What exactly are you looking for there, "
                   "and what would tell you it is NOT that?",
    TOP_CRITERIA: "How do you know it's this and not something that looks like it? "
                  "What's the tell?",
    FAILURE_BRANCH: "And when {last_action} doesn't fix it — what do you do next?",
}


def build_opening(gap) -> str:
    """Opening question, prefixed with the provenance line for failed-query gaps."""
    prov = provenance_line(gap)
    intent = (f"Open the interview about '{gap.title or gap.fault_class}'. Ask a "
              "specific first question about how they diagnose it — no warm-up.")
    if prov:
        intent = f"Start by saying, roughly: \"{prov}\" Then " + intent
    fallback = (f"{prov} When you see {(gap.title or gap.fault_class).lower()}, "
                "what's the first thing you check?").strip()
    return guard(lambda: chat(config.INTERVIEWER_MODEL, _PHRASE_SYSTEM, intent,
                              temperature=0.5),
                 fallback, label="opening_question")


def objection_probe(gap, objection: str) -> str:
    """After a validator reject: target the SPECIFIC objection, not the fault."""
    intent = (f"Last capture of '{gap.title or gap.fault_class}' was rejected for "
              f"this reason: \"{objection}\". Ask one targeted question that fills "
              "exactly that hole — nothing else.")
    fallback = (f"Last time, one thing was still missing on this: {objection}. "
                "Walk me through exactly that part.")
    return guard(lambda: chat(config.INTERVIEWER_MODEL, _PHRASE_SYSTEM, intent,
                              temperature=0.4),
                 fallback, label="objection_probe")


def next_question(gap, turns):
    """Core loop step. Returns (question_or_None, state, ready_bool).

    Resilient: if extraction or phrasing fails, we still return a usable
    question (or the last state) so the interview never dead-ends."""
    state = guard(lambda: extraction.extract_state(turns, gap),
                  {"steps": [], "decision_criteria": "", "branches": []},
                  label="extract_state")
    probe, ctx = _find_hole(state)
    if probe == DONE:
        return None, state, True

    intent = _PROBE_INTENT[probe].format(**ctx)
    template = _PROBE_TEMPLATE[probe].format(**ctx)
    recent = turns[-1]["text"] if turns else ""
    user = (f"Fault: {gap.title or gap.fault_class}. The engineer just said: "
            f"\"{recent}\".\nYour job right now: {intent}")
    question = guard(lambda: chat(config.INTERVIEWER_MODEL, _PHRASE_SYSTEM, user,
                                  temperature=0.5),
                     template, label="next_question")
    return question, state, False


# --- mid-answer interjection (push-to-talk chunk level) -------------------
_ACTION_WORDS = ("check", "swap", "replace", "adjust", "bump", "reflow", "clean",
                 "reseat", "tweak", "raise", "lower", "pull", "re-run", "rerun")
_CRITERION_WORDS = ("if", "when", "because", "looks", "reads", "shows", "you see",
                    "over", "under", "above", "below", "more than", "less than",
                    "degrees", "microns", "mils")


def should_interject(partial_text: str):
    """Cheap, low-latency check on a partial utterance. Names an action with no
    observable -> immediate probe; else None. Heuristic (no network) so it can
    fire mid-answer even offline."""
    t = partial_text.lower()
    if not any(w in t for w in _ACTION_WORDS):
        return None
    if any(w in t for w in _CRITERION_WORDS):
        return None
    return ("Hold on — before you move on: what are you looking for right there, "
            "and what would tell you it is NOT that?")
