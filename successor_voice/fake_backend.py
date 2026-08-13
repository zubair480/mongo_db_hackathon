"""In-process contract-faithful backend, for offline tests and demo fallback.

Implements the same request(method, path, json) surface as HttpTransport, so
BackendClient / HttpKnowledgeStore run identically against it with zero network.

MIRRORS THE REAL BACKEND (zubair480/mongo_db_hackathon @ 2676bd7). It emits his
exact /coverage gap shape — `origin`, and station_name/fault_code on TAXONOMY
gaps only. It deliberately does NOT invent `station_name` or `created_at` on
operator_query gaps, because he does not send them. A fake that supplied those
would make smoke_test.py green while the live demo stayed broken.

Set with_provenance=True to simulate the backend AFTER the two asks land — that
is how we prove the marquee line works the moment he ships them.
"""


class FakeTransport:
    def __init__(self, with_provenance: bool = False):
        self.procedures = {}
        self.with_provenance = with_provenance

        operator_gap = {
            "fault_class": "tombstoning", "priority": 100,
            "origin": "operator_query",
            "query_text": "0402s tombstoning on reflow 2",
            "gap_id": "68f0a1",
        }
        if with_provenance:
            # BACKEND ASK #1 + #2, simulated
            operator_gap["station_name"] = "Reflow 2"
            operator_gap["created_at"] = "Tuesday"

        self.gaps = [
            operator_gap,
            {"fault_class": "solder_bridging", "priority": 10, "origin": "taxonomy",
             "station_name": "Reflow", "fault_code": "SB-002"},
            {"fault_class": "head_in_pillow", "priority": 10, "origin": "taxonomy",
             "station_name": "Reflow", "fault_code": "HP-004"},
        ]

    def request(self, method, path, json=None):
        if method == "GET" and path == "/coverage":
            return {"captured": len(self.procedures), "total": 12,
                    "coverage_pct": round(100.0 * len(self.procedures) / 12, 1),
                    "by_station": {"Reflow": {"captured": 3, "total": 10}},
                    "gaps": [dict(g) for g in self.gaps]}

        if method == "GET" and path == "/health":
            return {"ok": True, "db": "successor_fake", "collections": {}}

        if method == "GET" and path == "/stations":
            return [{"station_id": "stn_reflow", "name": "Reflow",
                     "equipment_model": "Heller 1913 MK5"}]

        # his write endpoint is PLURAL and takes ProcedureIn
        if path == "/procedures":
            fc = json["fault_code"]
            self.procedures[fc] = json
            proc_id = f"proc_{fc.lower().replace('-', '_')}"
            # his _writeback_procedure marks the fault class captured, which
            # drops it out of /coverage gaps on the next call
            self.gaps = [g for g in self.gaps
                         if g.get("fault_code") != fc and g["fault_class"] != fc]
            return {"status": "validating", "fault_code": fc, "procedure_id": proc_id}

        if path == "/retrieve":
            q = (json.get("query_text", "") or "").lower()
            for stored_fc, doc in self.procedures.items():
                if stored_fc.split("-")[0].lower() in q:
                    return {"procedure_id": f"proc_{stored_fc.lower()}",
                            "fault_code": stored_fc,
                            "source_engineer": doc.get("engineer", "Ray Delgado"),
                            "success_rate": 0.875, "confidence": 0.91,
                            "steps": doc.get("steps", []), "gap_created": False,
                            "match_debug": {"keyword_hits": 3, "vector_score": 0.82,
                                            "rerank_score": 0.9}}
            return {"gap_created": True, "gap_id": "gap_new",
                    "fault_class_guess": "unknown"}

        # NOTE: no /gaps endpoint — he has none. backend_client.return_gap raises
        # before reaching transport, so this branch is never hit. Left absent on
        # purpose so nothing here implies the capability exists.
        raise ValueError(f"FakeTransport: unhandled {method} {path}")
