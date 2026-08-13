"""HTTP client for the teammate's FastAPI backend.

Every contract endpoint is here. A transport is injected so the exact same
client logic runs against the live server (HttpTransport) or an in-process
contract-faithful fake (fake_backend.FakeTransport) for offline tests.
"""
import requests

from . import config


class HttpTransport:
    def __init__(self, base_url=None, timeout=None):
        self.base_url = (base_url or config.BACKEND_URL).rstrip("/")
        self.timeout = timeout or config.BACKEND_TIMEOUT
        self._s = requests.Session()

    def request(self, method: str, path: str, json=None):
        r = self._s.request(method, f"{self.base_url}{path}", json=json,
                            timeout=self.timeout)
        r.raise_for_status()
        return r.json() if r.content else {}


class BackendClient:
    """Typed wrapper over the contract. Field names mirror the contract exactly."""

    def __init__(self, transport=None):
        self.t = transport or HttpTransport()

    # --- retrieval / state machine (teammate's; I only CONSUME these) ---
    def retrieve(self, query_text, station_id=None, board_rev=None, top_k=5):
        """POST /retrieve -> hit{procedure_id, steps, confidence, source_engineer,
        success_rate, match_debug} | gap{gap_created, gap_id, fault_class_guess}."""
        return self.t.request("POST", "/retrieve", {
            "query_text": query_text, "station_id": station_id,
            "board_rev": board_rev, "top_k": top_k,
        })

    def session_start(self, procedure_id, station_id=None, operator_id=None,
                      thread_id=None):
        return self.t.request("POST", "/session/start", {
            "procedure_id": procedure_id, "station_id": station_id,
            "operator_id": operator_id, "thread_id": thread_id,
        })

    def session_step(self, thread_id, worked: bool, step_index=None):
        return self.t.request("POST", "/session/step", {
            "thread_id": thread_id, "step_index": step_index, "worked": worked,
        })

    def session_get(self, thread_id):
        return self.t.request("GET", f"/session/{thread_id}")

    # --- coverage / gaps ---
    def coverage(self):
        return self.t.request("GET", "/coverage")

    def stations(self):
        return self.t.request("GET", "/stations")

    def health(self):
        return self.t.request("GET", "/health")

    # --- writes ---
    def upsert_procedure(self, doc: dict):
        """POST /procedures (plural) -> {status, fault_code, procedure_id}.
        `doc` must already be in his ProcedureIn shape — http_store maps it."""
        return self.t.request("POST", "/procedures", doc)

    # --- BACKEND ASK: no gap-return endpoint exists on his side. ---
    # He resolves operator_query gaps automatically inside _writeback_procedure
    # (knowledge_gaps.status -> "resolved"), but there is no way to push a fault
    # class BACK to the queue after a validator rejection. Raises rather than
    # silently no-op'ing, so a rejection can never look like it persisted.
    def return_gap(self, fault_class, reason, validator_objection=""):
        raise NotImplementedError(
            "No gap-return endpoint in the backend contract. "
            "BACKEND ASK: POST /gaps {fault_class, reason, validator_objection}."
        )
