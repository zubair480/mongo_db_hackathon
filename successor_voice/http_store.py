"""HttpKnowledgeStore — the same KnowledgeStore interface, backed by the real
FastAPI backend instead of the in-memory mock. Swapping this for MockKnowledgeStore
changes nothing else in the voice layer (that's the whole point of the seam).

Field reconciliation against the LIVE contract lives here and ONLY here.
Reconciled against zubair480/mongo_db_hackathon @ 2676bd7 (app.py + contract.py
read from source, not from a hand-written diff).

HIS SHAPES ARE CANONICAL. Everything below adapts to them.

  GET /coverage -> {captured, total, coverage_pct, by_station{},
                    gaps[{fault_class, priority, origin, ...}]}
      origin == "operator_query"  -> also {query_text, gap_id}
      origin == "taxonomy"        -> also {station_name, fault_code}

  POST /procedures (ProcedureIn) -> {status, fault_code, procedure_id}
      {fault_code*, fault_name, station_id, engineer, symptom*, steps[],
       decision_criteria, failure_branch}          (* = required)

Two vocabulary translations happen here. Both are load-bearing for the
"someone on Reflow 2 asked about this Tuesday" line:
  his `origin`            -> my `source`
  his "operator_query"    -> my "failed_query"   (interview_agent tests this
                             exact literal in effective_priority + build_opening)
"""
from .contracts import KnowledgeStore, CoverageGap, ProcedureDoc
from .backend_client import BackendClient

# his origin vocabulary -> mine (interview_agent.py keys off "failed_query")
_ORIGIN_TO_SOURCE = {
    "operator_query": "failed_query",
    "taxonomy": "taxonomy",
}


class HttpKnowledgeStore(KnowledgeStore):
    def __init__(self, client: BackendClient = None):
        self.client = client or BackendClient()

    # ---------------------------------------------------------------- reads --
    def get_coverage(self):
        data = self.client.coverage()
        gaps = []
        for g in data.get("gaps", []):
            origin = g.get("origin", "taxonomy")
            gaps.append(CoverageGap(
                fault_class=g.get("fault_class") or "",
                priority=g.get("priority", 10),
                source=_ORIGIN_TO_SOURCE.get(origin, "taxonomy"),
                # taxonomy gaps only
                station=g.get("station_name", ""),
                fault_code=g.get("fault_code", ""),
                # operator_query gaps only
                gap_id=str(g.get("gap_id", "")),
                query_text=g.get("query_text", ""),
                title=g.get("fault_class") or "",
                # NOT EXPOSED BY /coverage — see BACKEND ASKS in the report.
                # created_at drives the "on Tuesday" half of the marquee line.
                created_at=g.get("created_at", ""),
            ))
        return gaps

    def get_procedure(self, fault_class: str):
        # No get-by-class endpoint; /retrieve is text-keyed hybrid search.
        # The voice layer never reads procedures back, so None is correct.
        return None

    # --------------------------------------------------------------- writes --
    def upsert_procedure(self, doc: ProcedureDoc):
        res = self.client.upsert_procedure(_to_procedure_in(doc))
        if isinstance(res, dict) and res.get("procedure_id"):
            doc.procedure_id = res["procedure_id"]
        return res

    def mark_knowledge_gap(self, fault_class: str, reason: str):
        """BACKEND ASK: he has no gap-return endpoint.

        We do NOT invent one and do NOT pretend it worked. The interview must
        still continue (the operator-visible behaviour — an objection-targeted
        followup — is driven by the validator verdict, not by this call), so we
        log the failure loudly and return a marker the caller can inspect.
        Anything persisted-looking here would be a lie about Atlas state.
        """
        try:
            return self.client.return_gap(fault_class, reason,
                                          validator_objection=reason)
        except NotImplementedError as e:
            print(f"[http_store] NOT PERSISTED — gap '{fault_class}' was rejected "
                  f"({reason}) but cannot be returned to the queue: {e}")
            return {"persisted": False, "reason": reason,
                    "backend_ask": "POST /gaps"}


# -------------------------------------------------------------------------- #
# ProcedureDoc  ->  his ProcedureIn
# -------------------------------------------------------------------------- #
def _to_procedure_in(doc: ProcedureDoc) -> dict:
    """Map my richer ProcedureDoc onto his ProcedureIn.

    LOSSY, deliberately and visibly:
      branches[]  -> failure_branch   (list[Branch] flattened to one string)
      steps[].tools, confidence, role, evidence_quote, success_rate,
      captured_at, status, validator_verdict  -> DROPPED (no target field)

    `role` and `success_rate` are the two that cost us something real —
    see BACKEND ASKS in the report.
    """
    return {
        "fault_code": doc.fault_class,        # caller must pass his code, not a name
        "fault_name": doc.title or None,
        "station_id": None,                   # he derives it from fault_classes
        "engineer": doc.source_engineer or "Ray Delgado",
        "symptom": _symptom(doc),
        "steps": [_to_step(s, i) for i, s in enumerate(doc.steps)],
        "decision_criteria": doc.decision_criteria or None,
        "failure_branch": _flatten_branches(doc.branches),
    }


def _symptom(doc: ProcedureDoc) -> str:
    """ProcedureIn.symptom is REQUIRED and drives his embedding, but ProcedureDoc
    has no symptom field. Derived from what we do have — never left empty, since
    an empty symptom would poison the vector index."""
    for candidate in (doc.evidence_quote, doc.decision_criteria, doc.title,
                      doc.fault_class):
        if candidate:
            return candidate
    return doc.fault_class or "unspecified symptom"


def _to_step(step, i: int) -> dict:
    """Step(order, action, decision_criteria, tools) -> ProcedureStep(index,
    instruction, decision_criteria, on_fail_goto). `tools` has no target."""
    get = (lambda k, d=None: step.get(k, d)) if isinstance(step, dict) \
        else (lambda k, d=None: getattr(step, k, d))
    return {
        "index": get("order", i + 1) or (i + 1),
        "instruction": get("action", "") or "",
        "decision_criteria": get("decision_criteria") or None,
        "on_fail_goto": None,   # my Branch model is not per-step; see below
    }


def _flatten_branches(branches) -> str:
    """list[Branch] -> one string. His schema has a single free-text
    failure_branch, so multiple branches are joined rather than dropped."""
    if not branches:
        return None
    out = []
    for b in branches:
        get = (lambda k: b.get(k, "")) if isinstance(b, dict) \
            else (lambda k: getattr(b, k, ""))
        cond, action = get("condition"), get("then_action")
        out.append(f"{cond}: {action}" if cond and action else (action or cond))
    return " | ".join(x for x in out if x) or None
