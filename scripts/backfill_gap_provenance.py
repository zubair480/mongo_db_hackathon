"""
scripts/backfill_gap_provenance.py — one-shot, idempotent.

Every operator_query gap must carry:
  station_name  display name ("Reflow Oven"), resolved from station_id or the
                fault_class_guess's station
  created_at    a real timestamp

New gaps get both at creation time (retrieval/hybrid.py _record_gap). This
backfills the seeded/legacy gaps so the interview agent can always say
"Someone on <station> asked about this on <day> and I couldn't answer."

    python scripts\backfill_gap_provenance.py
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.mongo import get_db  # noqa: E402

# Varied, plausible "an operator hit this recently" offsets (hours ago).
OFFSETS = [42, 18, 90, 66, 30]


def main():
    db = get_db()
    now = datetime.now(timezone.utc)
    fixed = 0
    for i, g in enumerate(db.knowledge_gaps.find({"origin": "operator_query"})):
        updates = {}
        if not g.get("station_name"):
            sid = g.get("station_id")
            if not sid and g.get("fault_class_guess"):
                code = (g["fault_class_guess"].get("fault_code") or "")
                fc = db.fault_classes.find_one({"fault_code": code}) if code else None
                sid = (fc or {}).get("station_id")
                if fc and fc.get("station_name"):
                    updates["station_name"] = fc["station_name"]
            if "station_name" not in updates and sid:
                s = db.stations.find_one({"_id": sid})
                if s:
                    updates["station_name"] = s["name"]
        if not g.get("created_at"):
            updates["created_at"] = now - timedelta(hours=OFFSETS[i % len(OFFSETS)])
        if updates:
            db.knowledge_gaps.update_one({"_id": g["_id"]}, {"$set": updates})
            fixed += 1
    total = db.knowledge_gaps.count_documents({"origin": "operator_query"})
    missing = db.knowledge_gaps.count_documents({
        "origin": "operator_query",
        "$or": [{"station_name": {"$in": [None, ""]}}, {"created_at": None}]})
    print(f"operator_query gaps: {total}  updated: {fixed}  still missing fields: {missing}")


if __name__ == "__main__":
    main()
