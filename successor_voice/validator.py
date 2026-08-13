"""Validator gate — a SECOND model, independent of the extractor.

A procedure only becomes deployable if the validator agrees it is complete and
safe. Disagreement (validator fails it, or flags a safety issue) sends the
fault class back to the gap queue so the interview agent re-asks next session.
The verdict is stored on the doc either way, for auditability.
"""
from . import config
from .openrouter_client import chat_json
from .contracts import ProcedureDoc

_SYSTEM = """You are a safety-and-completeness reviewer for shop-floor \
troubleshooting procedures on an electronics (SMT) assembly line. A newer operator \
will follow this procedure by voice, alone, possibly under time pressure. Be \
strict. A procedure is deployable ONLY if:
  - it has concrete, ordered steps a non-expert can follow,
  - it states how to tell this fault from a look-alike (decision criteria),
  - it has at least one branch for when the primary fix fails,
  - it contains no step that is unsafe without a stated precaution
    (e.g. reaching into a hot reflow oven, mains power, moving rails).
Reward honesty about limits. Penalize confident-but-vague or unsafe guidance."""

_INSTRUCT = """Review this extracted procedure.

PROCEDURE JSON:
{doc}

Return JSON:
{{
  "verdict": "pass" | "fail",
  "completeness": 0.0-1.0,
  "safety_flags": [str],        // specific hazards or missing precautions
  "missing": [str],             // what still needs capturing
  "reasoning": str              // 1-2 sentences
}}"""


def validate(doc: ProcedureDoc) -> dict:
    import json
    user = _INSTRUCT.format(doc=json.dumps(doc.to_dict(), indent=2))
    verdict = chat_json(config.VALIDATOR_MODEL, _SYSTEM, user)
    # normalize
    verdict.setdefault("verdict", "fail")
    verdict.setdefault("safety_flags", [])
    verdict.setdefault("missing", [])
    verdict["validator_model"] = config.VALIDATOR_MODEL
    return verdict


def disagree(doc: ProcedureDoc, verdict: dict) -> bool:
    """Extractor 'thinks it's good' but validator says no => disagreement.
    Also any safety flag is an automatic block."""
    validator_fail = verdict.get("verdict") != "pass"
    has_safety_flag = bool(verdict.get("safety_flags"))
    extractor_confident = doc.confidence >= 0.6
    return has_safety_flag or (validator_fail and extractor_confident) or validator_fail


def gate(doc: ProcedureDoc, store) -> ProcedureDoc:
    """Run the gate and route the doc. Returns the doc with verdict + status set.

    - pass  -> status 'deployable', upsert
    - fail/disagree -> status 'knowledge_gap', mark gap so we re-ask next session
    """
    verdict = validate(doc)
    doc.validator_verdict = verdict

    if verdict.get("verdict") == "pass" and not disagree(doc, verdict):
        doc.status = "deployable"
        store.upsert_procedure(doc)
    else:
        doc.status = "knowledge_gap"
        store.upsert_procedure(doc)  # keep partial + verdict for next session
        reason = verdict.get("reasoning") or "validator rejected"
        if verdict.get("safety_flags"):
            reason = "SAFETY: " + "; ".join(verdict["safety_flags"])
        store.mark_knowledge_gap(doc.fault_class, reason)
    return doc
