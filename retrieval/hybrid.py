"""
retrieval/hybrid.py — hybrid retrieval for Successor.

  1. Atlas Search over fault_code + equipment_model + component_names (typo-tolerant)
  2. Atlas Vector Search over the symptom description
  3. Fuse the two ranked lists with rank fusion (Reciprocal Rank Fusion)
  4. final_score = rerank_score * success_rate * recency_decay
  5. Return match_debug showing which path contributed what
  6. If the top score is below threshold -> record a knowledge_gap and flag it

RRF is the portable "reranking API": MongoDB 8.1 exposes it natively as the
`$rankFusion` aggregation stage (see `rank_fusion_native_pipeline` below for the
one-query form). We run the two searches and fuse in-process so the demo works on
any Atlas tier, and we still get absolute per-path scores for match_debug.
"""

from __future__ import annotations

import math
import os
from datetime import datetime, timezone

from db.embeddings import embed
from db.mongo import get_db

VECTOR_INDEX = "procedures_vector"
SEARCH_INDEX = "procedures_search"

RRF_K = 60                    # standard RRF constant
TEXT_SCALE = 5.0              # Lucene-score saturation constant for confidence
# nomic-embed has a high cosine floor (unrelated text ~0.4). Map raw cosine to a
# calibrated relevance so an irrelevant nearest-neighbour -> ~0 and a true match
# -> ~1. Tuned empirically against seeded data (see smoke run).
# Calibrated from seeded data with nomic task prefixes: irrelevant nearest-
# neighbour cosine ~0.49-0.53, genuine matches ~0.70-0.77.
VEC_FLOOR = 0.55             # cosine at/below this = irrelevant
VEC_CEIL = 0.72              # cosine at/above this = strong match
CANDIDATES_PER_PATH = 20
RECENCY_HALFLIFE_DAYS = 45.0
GAP_THRESHOLD = float(os.getenv("SUCCESSOR_GAP_THRESHOLD", "0.15"))
# Two lists, each best-case contributes 1/(RRF_K+1); normalize by that max.
_RRF_MAX = 2.0 / (RRF_K + 1)


# --------------------------------------------------------------------------- #
# Path 1: Atlas Search (typo tolerant)
# --------------------------------------------------------------------------- #
def _text_search(db, req) -> list[dict]:
    should = []
    # free-text query hits every searchable field (canonical /retrieve only sends
    # query_text, so it must reach equipment/component/code too, typo-tolerant)
    if req.get("symptom"):
        should.append({"text": {
            "query": req["symptom"],
            "path": ["symptom", "fault_name", "equipment_model",
                     "component_names", "fault_code", "board_rev"],
            "fuzzy": {"maxEdits": 2}}})
    if req.get("fault_code"):
        should.append({"text": {"query": req["fault_code"], "path": "fault_code",
                                 "fuzzy": {"maxEdits": 1}, "score": {"boost": {"value": 3}}}})
    if req.get("equipment_model"):
        should.append({"text": {"query": req["equipment_model"], "path": "equipment_model",
                                 "fuzzy": {"maxEdits": 2}, "score": {"boost": {"value": 2}}}})
    for comp in req.get("component_names") or []:
        should.append({"text": {"query": comp, "path": "component_names",
                                 "fuzzy": {"maxEdits": 2}}})
    if req.get("board_rev"):
        should.append({"text": {"query": req["board_rev"], "path": "board_rev",
                                 "fuzzy": {"maxEdits": 1}}})
    if not should:
        return []

    pipeline = [
        {"$search": {"index": SEARCH_INDEX, "compound": {"should": should,
                     "minimumShouldMatch": 1}}},
        {"$limit": CANDIDATES_PER_PATH},
        {"$project": {"fault_code": 1, "fault_name": 1, "station_name": 1,
                      "equipment_model": 1, "engineer": 1, "symptom": 1,
                      "text_score": {"$meta": "searchScore"}}},
    ]
    try:
        return list(db.procedures.aggregate(pipeline))
    except Exception as e:  # index not ready / not present -> degrade to vector only
        print(f"[hybrid] text search unavailable, degrading to vector only: {e}")
        return []


# --------------------------------------------------------------------------- #
# Path 2: Atlas Vector Search
# --------------------------------------------------------------------------- #
def _vector_search(db, req) -> list[dict]:
    qv = embed(req["symptom"])
    vs = {"index": VECTOR_INDEX, "path": "symptom_embedding",
          "queryVector": qv, "numCandidates": 100, "limit": CANDIDATES_PER_PATH}
    # push structured filters into the vector index when provided
    flt = {}
    if req.get("station_id"):
        flt["station_id"] = req["station_id"]
    if req.get("equipment_model"):
        flt["equipment_model"] = req["equipment_model"]
    if flt:
        vs["filter"] = flt
    pipeline = [
        {"$vectorSearch": vs},
        {"$project": {"fault_code": 1, "fault_name": 1, "station_name": 1,
                      "equipment_model": 1, "engineer": 1, "symptom": 1,
                      "vector_score": {"$meta": "vectorSearchScore"}}},
    ]
    try:
        return list(db.procedures.aggregate(pipeline))
    except Exception as e:
        print(f"[hybrid] vector search unavailable: {e}")
        return []


# --------------------------------------------------------------------------- #
# success_rate + recency_decay from fix_attempts (source of truth)
# --------------------------------------------------------------------------- #
def _stats_for(db, proc_ids: list[str]) -> dict[str, dict]:
    if not proc_ids:
        return {}
    now = datetime.now(timezone.utc)
    out = {pid: {"success_rate": 0.5, "recency_decay": 0.5} for pid in proc_ids}
    cur = db.fix_attempts.aggregate([
        {"$match": {"procedure_id": {"$in": proc_ids}}},
        {"$group": {
            "_id": "$procedure_id",
            "attempts": {"$sum": 1},
            "successes": {"$sum": {"$cond": ["$worked", 1, 0]}},
            "last_success": {"$max": {"$cond": ["$worked", "$ts", None]}},
        }},
    ])
    for row in cur:
        attempts = row["attempts"] or 0
        rate = (row["successes"] / attempts) if attempts else 0.5
        last = row.get("last_success")
        if last is not None:
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            days = max(0.0, (now - last).total_seconds() / 86400.0)
            decay = 0.5 ** (days / RECENCY_HALFLIFE_DAYS)
        else:
            decay = 0.25  # captured but never succeeded -> stale
        out[row["_id"]] = {"success_rate": round(rate, 4),
                           "recency_decay": round(decay, 4)}
    return out


# --------------------------------------------------------------------------- #
# Fuse
# --------------------------------------------------------------------------- #
def hybrid_retrieve(symptom, fault_code=None, equipment_model=None,
                    component_names=None, station_id=None, board_rev=None,
                    top_k=5, db=None) -> dict:
    db = db if db is not None else get_db()
    req = {"symptom": symptom, "fault_code": fault_code,
           "equipment_model": equipment_model,
           "component_names": component_names or [],
           "station_id": station_id, "board_rev": board_rev}

    text_hits = _text_search(db, req)
    vec_hits = _vector_search(db, req)

    fused: dict[str, dict] = {}

    def ensure(doc):
        pid = doc["_id"]
        if pid not in fused:
            fused[pid] = {
                "procedure_id": pid,
                "fault_code": doc.get("fault_code"),
                "fault_name": doc.get("fault_name"),
                "station_name": doc.get("station_name"),
                "equipment_model": doc.get("equipment_model"),
                "engineer": doc.get("engineer"),
                "symptom": doc.get("symptom"),
                "text_rank": None, "text_score": None,
                "vector_rank": None, "vector_score": None,
                "rrf": 0.0,
            }
        return fused[pid]

    for rank, doc in enumerate(text_hits):
        row = ensure(doc)
        row["text_rank"] = rank
        row["text_score"] = round(float(doc.get("text_score", 0.0)), 4)
        row["rrf"] += 1.0 / (RRF_K + rank + 1)

    for rank, doc in enumerate(vec_hits):
        row = ensure(doc)
        row["vector_rank"] = rank
        row["vector_score"] = round(float(doc.get("vector_score", 0.0)), 4)
        row["rrf"] += 1.0 / (RRF_K + rank + 1)

    stats = _stats_for(db, list(fused.keys()))

    # Absolute relevance signals (for confidence + gap detection). Rank-based RRF
    # alone can't trip a gap because $vectorSearch always returns SOME neighbor;
    # we need how-good-is-the-best-hit, not just its ordering. Both signals must
    # be ABSOLUTE (comparable across queries), not normalized within one query.
    def _confidence(row) -> float:
        # text: saturating map of the (unbounded) Lucene score -> [0,1].
        ts = row["text_score"]
        text_conf = (1.0 - math.exp(-ts / TEXT_SCALE)) if ts else 0.0
        # vector: Atlas cosine score is (1+cos)/2 -> recover cosine, then map
        # through the calibrated [VEC_FLOOR, VEC_CEIL] window to [0,1].
        vs = row["vector_score"]
        if vs is None:
            vector_rel = 0.0
        else:
            cos = 2.0 * vs - 1.0
            vector_rel = max(0.0, min(1.0, (cos - VEC_FLOOR) / (VEC_CEIL - VEC_FLOOR)))
        return max(text_conf, vector_rel)

    matches = []
    for row in fused.values():
        norm_rrf = row["rrf"] / _RRF_MAX        # rank-fusion ordering, ~[0,1]
        st = stats.get(row["procedure_id"], {"success_rate": 0.5, "recency_decay": 0.5})
        conf = _confidence(row)
        # rerank_score = fused RELEVANCE: rank-fusion ordering blended with absolute
        # match quality, so a single strong semantic hit isn't buried by a mediocre
        # doc that merely appears in both lists.
        rerank = 0.5 * norm_rrf + 0.5 * conf
        # success_rate & recency modulate as tie-breakers (bounded so they never
        # override relevance): a proven, recent fix edges out an unproven one.
        final = rerank * (0.6 + 0.4 * st["success_rate"]) * (0.7 + 0.3 * st["recency_decay"])
        keyword_hits = 0 if row["text_rank"] is None else 1
        matches.append({
            "procedure_id": row["procedure_id"],
            "fault_code": row["fault_code"],
            "fault_name": row["fault_name"],
            "station_name": row["station_name"],
            "equipment_model": row["equipment_model"],
            "engineer": row["engineer"],
            "symptom": row["symptom"],
            "success_rate": st["success_rate"],
            "confidence": round(conf, 4),
            "match_debug": {
                "keyword_hits": keyword_hits,
                "text_rank": row["text_rank"],
                "text_score": row["text_score"],
                "vector_rank": row["vector_rank"],
                "vector_score": row["vector_score"],
                "rerank_score": round(rerank, 4),
                "success_rate": st["success_rate"],
                "recency_decay": st["recency_decay"],
                "confidence": round(conf, 4),
                "final_score": round(final, 6),
            },
        })

    matches.sort(key=lambda m: m["match_debug"]["final_score"], reverse=True)
    matches = matches[:top_k]

    # Nearest guess (best procedure even if it didn't clear the bar) — useful both
    # to the caller and as the fault_class_guess stored on a gap.
    guess = None
    if matches:
        guess = {"fault_code": matches[0]["fault_code"],
                 "fault_name": matches[0]["fault_name"],
                 "confidence": matches[0]["confidence"]}

    # Gap decision uses ABSOLUTE confidence of the best hit, not fused rank.
    top_conf = matches[0]["confidence"] if matches else 0.0
    gap_created, gap_id = False, None
    if top_conf < GAP_THRESHOLD:
        gap_created = True
        gap_id = _record_gap(db, req, top_conf, guess)

    return {
        "query": symptom,
        "matches": matches,
        "gap_created": gap_created,
        "gap_id": gap_id,
        "fault_class_guess": guess,
        "threshold": GAP_THRESHOLD,
    }


def _record_gap(db, req, top_score, guess=None) -> str:
    # Resolve the station_id to its human display name at creation time so the
    # interview agent can SAY it ("Someone on Reflow Oven asked about this...").
    station_name = None
    if req.get("station_id"):
        s = db.stations.find_one({"_id": req["station_id"]})
        station_name = s["name"] if s else req["station_id"]
    doc = {
        # operator_query gaps come from a real operator question the system could
        # not answer -> higher priority than taxonomy gaps (see /coverage).
        "origin": "operator_query",
        "priority": 100,
        "query_text": req["symptom"],
        "fault_class_guess": guess,
        "symptom": req["symptom"],
        "fault_code": req.get("fault_code"),
        "equipment_model": req.get("equipment_model"),
        "component_names": req.get("component_names"),
        "station_id": req.get("station_id"),
        "station_name": station_name,
        "board_rev": req.get("board_rev"),
        "top_score": round(top_score, 6),
        "threshold": GAP_THRESHOLD,
        "status": "open",
        "created_at": datetime.now(timezone.utc),
        "note": "Auto-created: no captured procedure cleared the confidence threshold.",
    }
    return str(db.knowledge_gaps.insert_one(doc).inserted_id)


# --------------------------------------------------------------------------- #
# Native one-query form (MongoDB 8.1+). Not used by default; here for teams on a
# new enough Atlas that want the server to do the fusion.
# --------------------------------------------------------------------------- #
def rank_fusion_native_pipeline(symptom: str, top_k: int = 5) -> list[dict]:
    qv = embed(symptom)
    return [
        {"$rankFusion": {
            "input": {"pipelines": {
                "vector": [{"$vectorSearch": {
                    "index": VECTOR_INDEX, "path": "symptom_embedding",
                    "queryVector": qv, "numCandidates": 100, "limit": CANDIDATES_PER_PATH}}],
                "text": [{"$search": {
                    "index": SEARCH_INDEX,
                    "text": {"query": symptom, "path": ["symptom", "fault_name"]}}},
                    {"$limit": CANDIDATES_PER_PATH}],
            }},
            "combination": {"weights": {"vector": 1, "text": 1}},
            "scoreDetails": True,
        }},
        {"$limit": top_k},
        {"$project": {"fault_code": 1, "fault_name": 1, "station_name": 1,
                      "scoreDetails": {"$meta": "scoreDetails"}}},
    ]


if __name__ == "__main__":
    import json
    res = hybrid_retrieve("solder bridges between fine pitch QFN pins on the printer")
    print(json.dumps(res, indent=2, default=str))
