"""
interview_mount.py — glue between Roshni's successor_voice interview layer and
THIS backend's Atlas + writeback. Her handlers stay untouched; this adapter makes
her KnowledgeStore read/write MY Atlas collections instead of her MockKnowledgeStore.

- get_coverage()      reads knowledge_gaps (operator_query -> 'failed_query') +
                      uncaptured fault_classes ('taxonomy') from Atlas
- upsert_procedure()  ONLY captures when the validator marked it 'deployable';
                      routes through the backend's POST /procedures writeback
- mark_knowledge_gap() records the validator's objection back on the gap
"""

from __future__ import annotations

from successor_voice.contracts import CoverageGap, KnowledgeStore, ProcedureDoc
from db.mongo import get_db

# Fireworks (OpenAI-compatible) models chosen to run her extractor/validator/
# interviewer without an OpenRouter key. Two different families keep the
# validator an independent second opinion, per her design.
FIREWORKS_BASE = "https://api.fireworks.ai/inference/v1"
# Three different families: extractor != validator keeps the gate independent.
# Chosen for latency + reliable content (some FW reasoning models return empty
# content / time out on large prompts).
EXTRACTOR_MODEL = "accounts/fireworks/models/deepseek-v4-flash"   # ~11s, great JSON
VALIDATOR_MODEL = "accounts/fireworks/models/minimax-m3"          # ~6s, well-calibrated
INTERVIEWER_MODEL = "accounts/fireworks/models/nemotron-lightning-3p5-30b-a3b"  # ~5s
LLM_TIMEOUT = 25.0   # was 12s in her config -> too aggressive, dropped valid-but-slow replies


def repoint_to_fireworks(config, api_key: str) -> None:
    """Point her openrouter_client at Fireworks. Call before any LLM call."""
    config.OPENROUTER_API_KEY = api_key
    config.OPENROUTER_BASE_URL = FIREWORKS_BASE
    config.EXTRACTOR_MODEL = EXTRACTOR_MODEL
    config.VALIDATOR_MODEL = VALIDATOR_MODEL
    config.INTERVIEWER_MODEL = INTERVIEWER_MODEL
    config.OPENROUTER_TIMEOUT = LLM_TIMEOUT
    # Preconfigure her cached client with a sane timeout + a single retry so a
    # slow reasoning model doesn't get multiplied into a 75s stall.
    from openai import OpenAI
    from successor_voice import openrouter_client as orc
    orc._client = OpenAI(base_url=FIREWORKS_BASE, api_key=api_key,
                         max_retries=1, timeout=LLM_TIMEOUT)


def _synth_fault_code(name: str) -> str:
    letters = "".join(c for c in name.upper() if c.isalnum())[:4] or "GEN"
    return f"NEW-{letters}"


class AtlasKnowledgeStore(KnowledgeStore):
    def __init__(self, writeback_fn):
        # writeback_fn(procedure_dict) -> the backend's _writeback_procedure(..., emit=False)
        self._writeback = writeback_fn

    # ---- READ: gaps from Atlas -------------------------------------------- #
    def get_coverage(self):
        db = get_db()
        gaps = []
        for g in db.knowledge_gaps.find({"status": "open"}).sort("priority", -1):
            guess = g.get("fault_class_guess") or {}
            fc = guess.get("fault_name") or g.get("query_text") or "unknown fault"
            station = ""
            if g.get("station_id"):
                s = db.stations.find_one({"_id": g["station_id"]})
                station = s["name"] if s else g["station_id"]
            created = g.get("created_at")
            gaps.append(CoverageGap(
                fault_class=fc, priority=int(g.get("priority", 100)),
                title=fc, source="failed_query", station=station,
                created_at=created.strftime("%A") if created else "",
                validator_objection=g.get("validator_objection", "")))
        for f in db.fault_classes.find({"captured": False}).sort("fault_code", 1):
            gaps.append(CoverageGap(
                fault_class=f["name"], priority=10, title=f["name"],
                source="taxonomy", station=f.get("station_name", "")))
        return gaps

    # ---- WRITE: only real captures reach Atlas as procedures --------------- #
    def upsert_procedure(self, doc: ProcedureDoc):
        db = get_db()
        if doc.status != "deployable":
            # validator rejected: keep the partial for audit, do NOT capture.
            db.procedure_drafts.replace_one(
                {"fault_class": doc.fault_class},
                {**doc.to_dict(), "status": doc.status}, upsert=True)
            return {"procedure_id": "", "status": doc.status}

        fc = db.fault_classes.find_one({"name": doc.fault_class})
        fault_code = fc["fault_code"] if fc else _synth_fault_code(doc.fault_class)

        steps = [{"index": i, "instruction": s.get("action", ""),
                  "decision_criteria": s.get("decision_criteria", ""),
                  "on_fail_goto": None}
                 for i, s in enumerate(doc.steps)]
        branch_texts = [f"{b.get('condition','')} -> {b.get('then_action','')}".strip(" ->")
                        for b in doc.branches if b.get("then_action")]
        if branch_texts and steps:
            alt = len(steps)
            steps[-1]["on_fail_goto"] = alt
            steps.append({"index": alt, "instruction": "ALTERNATE: " + branch_texts[0],
                          "decision_criteria": "", "on_fail_goto": None})

        payload = {
            "fault_code": fault_code,
            "fault_name": doc.title or doc.fault_class,
            "station_id": None,
            "engineer": doc.source_engineer or "Mei Chen",
            "symptom": doc.evidence_quote or doc.title or doc.fault_class,
            "steps": steps,
            "decision_criteria": doc.decision_criteria,
            "failure_branch": "; ".join(branch_texts),
        }
        self._writeback(payload)      # writes proc, marks captured, resolves gap (emit handled by caller)
        doc.procedure_id = "proc_" + fault_code.lower().replace("-", "_")
        return {"procedure_id": doc.procedure_id, "status": "deployable"}

    def mark_knowledge_gap(self, fault_class: str, reason: str):
        get_db().knowledge_gaps.update_many(
            {"status": "open", "fault_class_guess.fault_name": fault_class},
            {"$set": {"validator_objection": reason}, "$inc": {"priority": 5}})

    def get_procedure(self, fault_class: str):
        return None
