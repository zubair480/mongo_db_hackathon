"""
interview_hardening.py — make Roshni's extractor/validator survive open-model
JSON flakiness structurally, not by shopping for models.

Extraction:  schema-validate the model's JSON. On malformed output, retry ONCE
             with the parse error appended. On second failure, fall back to a
             deterministic partial extraction that keeps the interview alive.
Validation:  same retry, but fail CLOSED — unusable validator output => "fail",
             never a false capture.

app.py monkeypatches extraction.extract_state and validator.validate with these,
so her handlers call them unchanged.
"""

from __future__ import annotations

import json
import re

from successor_voice import config, extraction, validator
from successor_voice.openrouter_client import _loads, chat

_JSON_ONLY = "\n\nRespond with ONLY a valid JSON object. No prose, no code fences."


# --------------------------------------------------------------------------- #
# schema coercion for the extractor's state dict
# --------------------------------------------------------------------------- #
def _coerce_state(d) -> dict:
    if not isinstance(d, dict):
        d = {}
    steps = []
    for i, s in enumerate(d.get("steps") or []):
        if isinstance(s, dict):
            steps.append({"order": s.get("order", i + 1),
                          "action": str(s.get("action", "")),
                          "decision_criteria": str(s.get("decision_criteria", "")),
                          "tools": s.get("tools") or []})
        elif isinstance(s, str):
            steps.append({"order": i + 1, "action": s, "decision_criteria": "", "tools": []})
    branches = []
    for b in d.get("branches") or []:
        if isinstance(b, dict):
            branches.append({"condition": str(b.get("condition", "")),
                             "then_action": str(b.get("then_action", "")),
                             "leads_to": str(b.get("leads_to", ""))})
        elif isinstance(b, str):
            branches.append({"condition": "", "then_action": b, "leads_to": ""})
    return {"steps": steps,
            "decision_criteria": str(d.get("decision_criteria") or ""),
            "branches": branches,
            "evidence_quote": str(d.get("evidence_quote") or ""),
            "success_rate": str(d.get("success_rate") or ""),
            "equipment": str(d.get("equipment") or ""),
            "missing": list(d.get("missing") or [])}


def _schema_ok(d: dict) -> bool:
    return (isinstance(d.get("steps"), list)
            and isinstance(d.get("branches"), list)
            and isinstance(d.get("decision_criteria"), str))


_ACTION = ("check", "inspect", "verify", "measure", "x-ray", "xray", "reduce",
           "increase", "clean", "replace", "swap", "reflow", "adjust", "confirm",
           "pull", "look", "raise", "lower", "re-run", "rerun", "reball")


def _deterministic_extract(turns, gap) -> dict:
    """Last-resort parse so the interview never dead-ends. Crude but structured."""
    text = " ".join(t["text"] for t in turns if t.get("role") == "engineer")
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    steps, branches, crit = [], [], ""
    for s in sentences:
        sl = s.lower()
        if (sl.startswith(("if ", "when ")) and
                any(w in sl for w in ("doesn't", "does not", "fail", "not fix", "still", "won't"))):
            branches.append({"condition": s, "then_action": s, "leads_to": ""})
        elif any(sl.startswith(v) or f" {v} " in sl for v in _ACTION):
            steps.append({"order": len(steps) + 1, "action": s,
                          "decision_criteria": "", "tools": []})
        elif not crit and any(k in sl for k in ("tell", "know it", "not a", "versus", " vs ", "confirm it")):
            crit = s
    if not steps and sentences:
        steps = [{"order": 1, "action": sentences[0], "decision_criteria": "", "tools": []}]
    if not crit:
        crit = f"Confirm it is {gap.fault_class} and not a look-alike before acting."
    if not branches:
        branches = [{"condition": "if the primary fix does not resolve it",
                     "then_action": "escalate to the process engineer with the boards",
                     "leads_to": ""}]
    return {"steps": steps, "decision_criteria": crit, "branches": branches,
            "evidence_quote": sentences[0] if sentences else "",
            "success_rate": "", "equipment": "SMT line",
            "missing": ["auto-extracted on model fallback; verify with engineer"]}


def hardened_extract_state(turns, gap) -> dict:
    system = extraction._SYSTEM + _JSON_ONLY
    user = extraction._INSTRUCT.format(
        fault_class=gap.fault_class, title=getattr(gap, "title", "") or gap.fault_class,
        transcript=extraction._fmt_transcript(turns))
    err = ""
    for attempt in range(2):
        prompt = user if attempt == 0 else (
            user + f"\n\nYour previous reply could not be parsed ({err}). "
                   "Return ONLY the JSON object with the exact keys.")
        try:
            data = _loads(chat(config.EXTRACTOR_MODEL, system, prompt,
                               temperature=0.0 if attempt else 0.2))
            state = _coerce_state(data)
            if _schema_ok(state):
                return state
            err = "missing/invalid required keys"
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
    print(f"[hardening] extractor fell back to deterministic parse ({err})")
    return _deterministic_extract(turns, gap)


def hardened_validate(doc) -> dict:
    """Independent validator, FAIL CLOSED on unusable output."""
    system = validator._SYSTEM + _JSON_ONLY
    user = validator._INSTRUCT.format(doc=json.dumps(doc.to_dict(), indent=2))
    for attempt in range(2):
        prompt = user if attempt == 0 else (
            user + "\n\nYour previous reply was unparseable. Return ONLY the JSON verdict.")
        try:
            v = _loads(chat(config.VALIDATOR_MODEL, system, prompt, temperature=0.0))
            if not isinstance(v, dict):
                raise ValueError("not an object")
            v.setdefault("verdict", "fail")
            v.setdefault("safety_flags", [])
            v.setdefault("missing", [])
            v.setdefault("completeness", 0.0)
            v.setdefault("reasoning", "")
            if v["verdict"] not in ("pass", "fail"):
                v["verdict"] = "fail"
            v["validator_model"] = config.VALIDATOR_MODEL
            return v
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
    print(f"[hardening] validator failing CLOSED ({last})")
    return {"verdict": "fail", "completeness": 0.0, "safety_flags": [],
            "missing": ["validator_output_unusable"],
            "reasoning": "validator unreachable or unparseable; failing closed",
            "validator_model": config.VALIDATOR_MODEL}
