"""HttpKnowledgeStore — the same KnowledgeStore interface, backed by the real
FastAPI backend instead of the in-memory mock. Swapping this for MockKnowledgeStore
changes nothing else in the voice layer (that's the whole point of the seam).

Field reconciliation against the contract lives here and ONLY here.

Live /coverage gap shape (backend canonical, see app.py coverage()):
  operator_query: {fault_class, priority, origin:"operator_query",
                   station_name, created_at: ISO|null, query_text, gap_id}
  taxonomy:       {fault_class, priority, origin:"taxonomy",
                   station_name, created_at: null, fault_code}
"""
import datetime as _dt

from .contracts import KnowledgeStore, CoverageGap, ProcedureDoc
from .backend_client import BackendClient


def _speakable_when(iso: str) -> str:
    """ISO timestamp -> the word the agent says ('Tuesday')."""
    if not iso:
        return ""
    try:
        return _dt.datetime.fromisoformat(iso).strftime("%A")
    except ValueError:
        return iso


class HttpKnowledgeStore(KnowledgeStore):
    def __init__(self, client: BackendClient = None):
        self.client = client or BackendClient()

    def get_coverage(self):
        data = self.client.coverage()
        gaps = []
        for g in data.get("gaps", []):
            operator = g.get("origin") == "operator_query"
            gaps.append(CoverageGap(
                fault_class=g["fault_class"],
                priority=g["priority"],
                title=g.get("query_text") or g["fault_class"],
                source="failed_query" if operator else "taxonomy",
                station=g.get("station_name", ""),
                created_at=_speakable_when(g.get("created_at") or ""),
                validator_objection=g.get("validator_objection", ""),
            ))
        return gaps

    def upsert_procedure(self, doc: ProcedureDoc):
        # MISMATCH #2: contract has no procedure-write endpoint. Uses proposed
        # POST /procedure. If teammate captures inside /interview/answer instead,
        # this becomes a no-op and capture routes through interview_handlers.
        res = self.client.upsert_procedure(doc.to_dict())
        if isinstance(res, dict) and res.get("procedure_id"):
            doc.procedure_id = res["procedure_id"]
        return res

    def mark_knowledge_gap(self, fault_class: str, reason: str):
        # carries the validator's specific objection back to the queue (Phase 2)
        objection = reason
        return self.client.return_gap(fault_class, reason, validator_objection=objection)

    def get_procedure(self, fault_class: str):
        # No direct get-by-class in the contract (/query is text-keyed retrieval).
        # Returning None is fine; the voice layer never reads procedures back.
        return None
