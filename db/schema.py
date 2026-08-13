"""
db/schema.py — create collections + Atlas indexes for Successor.

INDEXES FIRST: Atlas Search / Vector Search indexes build asynchronously and can
take a minute+. Run this BEFORE seed.py so they're building while you seed.

    set MONGODB_URI=mongodb+srv://user:pass@cluster.xxxx.mongodb.net/
    python db/schema.py

Requires an Atlas cluster (M0+ supports Search + Vector Search).
"""

from __future__ import annotations

import time

from pymongo.errors import OperationFailure

from db.embeddings import EMBED_DIM
from db.mongo import COLLECTIONS, get_db

VECTOR_INDEX = "procedures_vector"
SEARCH_INDEX = "procedures_search"


def ensure_collections(db):
    existing = set(db.list_collection_names())
    for name in COLLECTIONS:
        if name not in existing:
            db.create_collection(name)
            print(f"  created collection: {name}")
        else:
            print(f"  collection exists : {name}")


def ensure_btree_indexes(db):
    """Plain indexes that back exact lookups and the checkpointer."""
    db.procedures.create_index("fault_code")
    db.procedures.create_index("station_id")
    db.fault_classes.create_index("fault_code", unique=True)
    db.fault_classes.create_index("captured")
    db.fix_attempts.create_index([("procedure_id", 1), ("ts", -1)])
    db.knowledge_gaps.create_index([("created_at", -1)])
    # LangGraph Mongo checkpointer keys off thread_id.
    db.checkpoints.create_index("thread_id")
    print("  b-tree indexes ensured")


def _existing_search_indexes(coll) -> set[str]:
    try:
        return {ix["name"] for ix in coll.list_search_indexes()}
    except OperationFailure as e:
        raise SystemExit(
            "Could not list search indexes — this needs an Atlas cluster "
            f"(not a local mongod). Original error: {e}"
        )


def _wait_index_gone(coll, name, timeout_s=60):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if name not in {ix["name"] for ix in coll.list_search_indexes()}:
            return
        time.sleep(3)


def _vector_index_dims(coll) -> int | None:
    """Return the numDimensions of the existing vector index, or None."""
    for ix in coll.list_search_indexes():
        if ix["name"] == VECTOR_INDEX:
            fields = (ix.get("latestDefinition") or ix.get("definition") or {}).get("fields", [])
            for f in fields:
                if f.get("type") == "vector":
                    return f.get("numDimensions")
    return None


def ensure_vector_index(db):
    coll = db.procedures
    if VECTOR_INDEX in _existing_search_indexes(coll):
        dims = _vector_index_dims(coll)
        if dims == EMBED_DIM:
            print(f"  vector index exists: {VECTOR_INDEX} (dims={dims})")
            return
        # Dimension mismatch (e.g. embedding model changed) -> drop + recreate.
        print(f"  vector index dims {dims} != {EMBED_DIM}; dropping to recreate")
        coll.drop_search_index(VECTOR_INDEX)
        _wait_index_gone(coll, VECTOR_INDEX)
    definition = {
        "fields": [
            {
                "type": "vector",
                "path": "symptom_embedding",
                "numDimensions": EMBED_DIM,
                "similarity": "cosine",
            },
            {"type": "filter", "path": "station_id"},
            {"type": "filter", "path": "equipment_model"},
        ]
    }
    coll.create_search_index(
        {"name": VECTOR_INDEX, "type": "vectorSearch", "definition": definition}
    )
    print(f"  creating vector index: {VECTOR_INDEX} (building async)")


def ensure_search_index(db):
    """
    Atlas Search over procedures. Typo tolerance is applied at QUERY time via the
    text operator's `fuzzy` option (see hybrid.py); the index just needs these
    fields analyzed as strings (+ autocomplete for board_rev / fault_code).
    """
    coll = db.procedures
    if SEARCH_INDEX in _existing_search_indexes(coll):
        print(f"  search index exists: {SEARCH_INDEX}")
        return
    definition = {
        "mappings": {
            "dynamic": False,
            "fields": {
                "equipment_model": [
                    {"type": "string"},
                    {"type": "autocomplete", "tokenization": "edgeGram"},
                ],
                "fault_code": [
                    {"type": "string"},
                    {"type": "autocomplete", "tokenization": "edgeGram"},
                ],
                "component_names": {"type": "string"},
                "board_rev": [
                    {"type": "string"},
                    {"type": "autocomplete", "tokenization": "edgeGram"},
                ],
                "fault_name": {"type": "string"},
                "symptom": {"type": "string"},
            },
        }
    }
    coll.create_search_index(
        {"name": SEARCH_INDEX, "type": "search", "definition": definition}
    )
    print(f"  creating search index: {SEARCH_INDEX} (building async)")


def wait_until_ready(db, timeout_s=120):
    """Best-effort poll so the caller knows when queries will work."""
    coll = db.procedures
    deadline = time.time() + timeout_s
    targets = {VECTOR_INDEX, SEARCH_INDEX}
    while time.time() < deadline:
        try:
            status = {ix["name"]: ix.get("status") for ix in coll.list_search_indexes()}
        except OperationFailure:
            return
        ready = {n for n in targets if status.get(n) == "READY"}
        print(f"  index status: {status}")
        if ready == targets:
            print("  all search indexes READY")
            return
        time.sleep(5)
    print("  (timeout waiting for indexes; they may still be building — that's OK)")


def main():
    db = get_db()
    print("Ensuring collections...")
    ensure_collections(db)
    print("Ensuring b-tree indexes...")
    ensure_btree_indexes(db)
    print("Ensuring Atlas Search / Vector indexes...")
    ensure_vector_index(db)
    ensure_search_index(db)
    print("Waiting for search indexes to build (safe to Ctrl-C; seeding can proceed)...")
    wait_until_ready(db)
    print("Schema setup done.")


if __name__ == "__main__":
    main()
