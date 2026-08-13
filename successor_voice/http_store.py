"""HttpKnowledgeStore — the same KnowledgeStore interface, backed by the real
FastAPI backend instead of the in-memory mock. Swapping this for MockKnowledgeStore
changes nothing else in the voice layer (that's the whole point of the seam).

Field reconciliation against the contract lives here and ONLY here.
"""
from .contracts import KnowledgeStore, CoverageGap, ProcedureDoc
from .backend_client import BackendClient


class HttpKnowledgeStore(KnowledgeStore):
    def __init__(self, client: BackendClient = None):
        self.client = client or BackendClient()

    def get_coverage(self):
        data = self.client.coverage()
        gaps = []
        for g in data.get("gaps", []):
            gaps.append(CoverageGap(
                fault_class=g["fault_class"],
                priority=g["priority"],
                # provenance fields: present only if the backend exposes them
                # (MISMATCH #3 — contract's gaps[] is just {fault_class, priority})
                title=g.get("title", ""),
                source=g.get("source", "taxonomy"),
                station=g.get("station", ""),
                created_at=g.get("created_at", ""),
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
