"""Structured extraction: conversation -> ProcedureDoc.

Two entry points:
  extract_state()  — run each turn over the transcript-so-far to get the
                     current partial procedure (drives the interrogator).
  finalize()       — freeze the collected state into a ProcedureDoc with a
                     self-rated confidence, ready for the validator gate.
"""
from . import config
from .openrouter_client import chat_json
from .contracts import ProcedureDoc, Step, Branch

_SYSTEM = """You are extracting a repeatable troubleshooting procedure from a \
transcript of a process engineer being interviewed about an electronics assembly \
fault. Capture only what the engineer actually said — never invent steps, criteria, \
or numbers. If something is vague or missing, leave it empty and list it in \
missing[]. Preserve one short verbatim quote as evidence."""

_INSTRUCT = """Fault class being discussed: {fault_class} ({title}).

Return JSON with exactly these keys:
{{
  "steps": [{{"order": int, "action": str, "decision_criteria": str, "tools": [str]}}],
  "decision_criteria": str,   // top level: how you confirm it is THIS fault, not a look-alike
  "branches": [{{"condition": str, "then_action": str, "leads_to": str}}],
  "evidence_quote": str,      // one short verbatim line from the engineer
  "success_rate": str,        // e.g. "seven of eight times", "" if not stated
  "equipment": str,           // e.g. "line-3 reflow oven", "" if not stated
  "missing": [str]            // what a next-shift operator would still not know
}}

decision_criteria on a step = the observable that tells you to act (or not).
A branch = what to do WHEN the primary fix does not work. Leave empty rather \
than guess.

TRANSCRIPT:
{transcript}"""


def _fmt_transcript(turns) -> str:
    return "\n".join(f"{t['role'].upper()}: {t['text']}" for t in turns)


def extract_state(turns, gap) -> dict:
    """Return the current partial procedure state for the fault class."""
    user = _INSTRUCT.format(
        fault_class=gap.fault_class, title=gap.title,
        transcript=_fmt_transcript(turns),
    )
    return chat_json(config.EXTRACTOR_MODEL, _SYSTEM, user)


def capture_ready(state: dict) -> bool:
    """The hard gate: steps + top decision criteria + at least one branch."""
    return (
        bool(state.get("steps"))
        and bool((state.get("decision_criteria") or "").strip())
        and bool(state.get("branches"))
    )


def confidence(state: dict) -> float:
    """Cheap self-rating from structural completeness. 0..1."""
    score = 0.0
    if state.get("steps"):
        score += 0.35
        # bonus if steps carry their own decision criteria
        crit = [s for s in state["steps"] if (s.get("decision_criteria") or "").strip()]
        score += 0.20 * (len(crit) / max(1, len(state["steps"])))
    if (state.get("decision_criteria") or "").strip():
        score += 0.20
    if state.get("branches"):
        score += 0.20
    if state.get("missing"):
        score -= 0.10 * min(3, len(state["missing"]))
    return round(max(0.0, min(1.0, score)), 2)


def finalize(state, gap, source_engineer, captured_at) -> ProcedureDoc:
    steps = [Step(order=s.get("order", i + 1), action=s.get("action", ""),
                  decision_criteria=s.get("decision_criteria", ""),
                  tools=s.get("tools", []))
             for i, s in enumerate(state.get("steps", []))]
    branches = [Branch(condition=b.get("condition", ""),
                       then_action=b.get("then_action", ""),
                       leads_to=b.get("leads_to", ""))
                for b in state.get("branches", [])]
    return ProcedureDoc(
        fault_class=gap.fault_class,
        title=gap.title,
        equipment=state.get("equipment", "") or "SMT line",
        steps=[s.__dict__ for s in steps],
        decision_criteria=state.get("decision_criteria", ""),
        branches=[b.__dict__ for b in branches],
        source_engineer=source_engineer,
        confidence=confidence(state),
        evidence_quote=state.get("evidence_quote", ""),
        success_rate=state.get("success_rate", ""),
        captured_at=captured_at,
        status="needs_review",
    )
