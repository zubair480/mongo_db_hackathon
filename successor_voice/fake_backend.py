"""In-process contract-faithful backend, for offline tests and demo fallback.

Implements the same request(method, path, json) surface as HttpTransport, so
BackendClient / HttpKnowledgeStore run identically against it with zero network.
Includes the two PROPOSED write endpoints (/procedure, /gap) and returns gaps
WITH provenance so Phase 2 is demonstrable end to end.
"""


class FakeTransport:
    def __init__(self):
        self.procedures = {}
        self.gaps = [
            {"fault_class": "tombstoning", "priority": 70,
             "title": "Tombstoning on 0402 chip caps", "source": "failed_query",
             "station": "Reflow 2", "created_at": "Tuesday", "validator_objection": ""},
            {"fault_class": "solder_bridging", "priority": 80,
             "title": "Solder bridging on fine-pitch QFP", "source": "taxonomy",
             "station": "", "created_at": "", "validator_objection": ""},
            {"fault_class": "head_in_pillow", "priority": 60,
             "title": "Head-in-pillow on BGA", "source": "taxonomy",
             "station": "", "created_at": "", "validator_objection": ""},
        ]

    def request(self, method, path, json=None):
        if method == "GET" and path == "/coverage":
            return {"captured": len(self.procedures), "total": 12,
                    "by_station": {"Reflow 2": 3, "Print": 4},
                    "gaps": [dict(g) for g in self.gaps]}

        if path == "/procedure":
            fc = json["fault_class"]
            self.procedures[fc] = json
            # a deployable capture clears it from the gap list
            if json.get("status") == "deployable":
                self.gaps = [g for g in self.gaps if g["fault_class"] != fc]
            return {"procedure_id": f"proc_{fc}"}

        if path == "/gap":
            fc = json["fault_class"]
            for g in self.gaps:
                if g["fault_class"] == fc:
                    g["priority"] += 5
                    g["validator_objection"] = json.get("validator_objection", "")
                    break
            return {"ok": True}

        if path == "/query":
            fc = (json.get("query_text", "") or "").lower()
            for stored_fc, doc in self.procedures.items():
                if stored_fc.split("_")[0] in fc:
                    return {"procedure_id": f"proc_{stored_fc}", **doc}
            return {"gap_created": True, "gap_id": "gap_new",
                    "fault_class_guess": "unknown"}

        raise ValueError(f"FakeTransport: unhandled {method} {path}")
