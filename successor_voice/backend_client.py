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
    def query(self, station_id, query_text, board_rev):
        return self.t.request("POST", "/query", {
            "station_id": station_id, "query_text": query_text, "board_rev": board_rev,
        })

    def step_advance(self, thread_id, step_index, worked: bool):
        return self.t.request("POST", "/step/advance", {
            "thread_id": thread_id, "step_index": step_index, "worked": worked,
        })

    # --- coverage / gaps ---
    def coverage(self):
        return self.t.request("GET", "/coverage")

    # --- writes my layer needs but the contract does NOT define (see report) ---
    # Proposed additions: POST /procedure, POST /gap. Flagged as MISMATCH #2.
    def upsert_procedure(self, doc: dict):
        return self.t.request("POST", "/procedure", doc)

    def return_gap(self, fault_class, reason, validator_objection=""):
        return self.t.request("POST", "/gap", {
            "fault_class": fault_class, "reason": reason,
            "validator_objection": validator_objection,
        })
