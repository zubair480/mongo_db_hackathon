"""
graph/procedure_graph.py — LangGraph one-step-at-a-time procedure executor.

Guarantees demanded by the spec:
  * Runs a retrieved procedure ONE STEP AT A TIME. Never dumps the whole thing.
  * After each step, PAUSES and waits for the operator's worked = true/false.
  * worked=false walks to the next fallback the engineer described; the final
    fallback step IS the ALTERNATE path Mei documented. worked=true resolves.
  * MongoDB checkpointer, one thread_id per repair session.
  * Survives process kill: state lives in Mongo, get_session() rehydrates the
    exact pending step after a restart; step_session() resumes from there.

Traversal model (kept deliberately simple + robust for the shop floor):
    present step i  ->  worked?
        true  -> RESOLVED (done)
        false -> step i+1 (the engineer's next fallback)
    running past the last step -> EXHAUSTED (escalate). The last step is the
    documented ALTERNATE, so a chain of falses branches into it exactly once.
`on_fail_goto` is carried through on each step for the UI, but traversal is the
linear fallback chain above so no step is ever unreachable.
"""

from __future__ import annotations

import uuid
from typing import Any, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from db.mongo import DB_NAME, get_client, get_db

NODE = "present_and_wait"


class RepairState(TypedDict, total=False):
    procedure_id: str
    fault_name: str
    steps: list[dict]
    index: int
    status: str          # in_progress | resolved | exhausted
    on_alternate: bool
    history: list[dict]


# --------------------------------------------------------------------------- #
# The single node: present current step, wait for `worked`, then route.
# --------------------------------------------------------------------------- #
def _present_and_wait(state: RepairState) -> dict[str, Any]:
    idx = state["index"]
    steps = state["steps"]
    step = steps[idx]

    # Pause here. The API layer resumes with Command(resume=<bool worked>).
    worked = interrupt({"await": "worked", "step_index": idx,
                        "instruction": step["instruction"]})

    entry = {"step_index": idx, "instruction": step["instruction"], "worked": bool(worked)}
    history = state.get("history", []) + [entry]

    if worked:
        return {"status": "resolved", "history": history}

    nxt = idx + 1
    if nxt < len(steps):
        return {"index": nxt, "history": history,
                "on_alternate": nxt == len(steps) - 1}
    return {"status": "exhausted", "history": history}


def _route(state: RepairState) -> str:
    return END if state.get("status", "in_progress") != "in_progress" else NODE


# --------------------------------------------------------------------------- #
# Build + compile (cached; checkpointer persists to Mongo across API calls)
# --------------------------------------------------------------------------- #
_graph = None


def _make_checkpointer():
    from langgraph.checkpoint.mongodb import MongoDBSaver

    client = get_client()
    # Persistent saver on our shared client; collection name matches schema.py.
    try:
        return MongoDBSaver(client, db_name=DB_NAME,
                            checkpoint_collection_name="checkpoints",
                            writes_collection_name="checkpoint_writes")
    except TypeError:
        # Older/newer signature fallback.
        return MongoDBSaver(client, db_name=DB_NAME)


def get_graph():
    global _graph
    if _graph is None:
        builder = StateGraph(RepairState)
        builder.add_node(NODE, _present_and_wait)
        builder.add_edge(START, NODE)
        builder.add_conditional_edges(NODE, _route, {NODE: NODE, END: END})
        _graph = builder.compile(checkpointer=_make_checkpointer())
    return _graph


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


# --------------------------------------------------------------------------- #
# View helper: turn checkpoint state into the contract's SessionState shape
# --------------------------------------------------------------------------- #
def _view(thread_id: str) -> Optional[dict]:
    graph = get_graph()
    snap = graph.get_state(_config(thread_id))
    if not snap.values:
        return None
    v = snap.values
    steps = v.get("steps", [])
    idx = v.get("index", 0)
    status = v.get("status", "in_progress")
    pending = bool(snap.next)  # a node is waiting -> we're mid-procedure
    if status == "in_progress" and not pending:
        status = "in_progress"
    current = steps[idx] if (status == "in_progress" and idx < len(steps)) else None
    return {
        "thread_id": thread_id,
        "procedure_id": v.get("procedure_id"),
        "fault_name": v.get("fault_name"),
        "status": status,
        "current_step": current,
        "step_number": idx + 1,
        "total_steps": len(steps),
        "on_alternate_path": v.get("on_alternate", False),
        "history": v.get("history", []),
    }


# --------------------------------------------------------------------------- #
# Public API used by app.py
# --------------------------------------------------------------------------- #
def start_session(procedure_id: str, thread_id: Optional[str] = None,
                  operator: Optional[str] = None) -> dict:
    graph = get_graph()
    thread_id = thread_id or uuid.uuid4().hex
    cfg = _config(thread_id)

    # Idempotent / resume-safe: if this thread already has state, return it.
    existing = graph.get_state(cfg)
    if existing.values:
        return _view(thread_id)

    proc = get_db().procedures.find_one({"_id": procedure_id})
    if not proc:
        raise KeyError(f"procedure not found: {procedure_id}")

    initial: RepairState = {
        "procedure_id": procedure_id,
        "fault_name": proc.get("fault_name"),
        "steps": proc.get("steps", []),
        "index": 0,
        "status": "in_progress",
        "on_alternate": False,
        "history": [],
    }
    graph.invoke(initial, cfg)  # runs to the first interrupt (step 0), then pauses
    return _view(thread_id)


def step_session(thread_id: str, worked: bool) -> dict:
    graph = get_graph()
    cfg = _config(thread_id)
    if not graph.get_state(cfg).values:
        raise KeyError(f"no session for thread_id: {thread_id}")
    graph.invoke(Command(resume=bool(worked)), cfg)  # resume -> advance one step
    return _view(thread_id)


def get_session(thread_id: str) -> Optional[dict]:
    """Resume-safe read. Works after a full process restart."""
    return _view(thread_id)


if __name__ == "__main__":
    import json

    # Quick smoke test against a seeded procedure.
    proc = get_db().procedures.find_one({"fault_code": "PP-001"})
    tid = "demo-" + uuid.uuid4().hex[:8]
    print("START:", json.dumps(start_session(proc["_id"], tid), indent=2, default=str))
    print("STEP false:", json.dumps(step_session(tid, False), indent=2, default=str))
    print("RESUME view:", json.dumps(get_session(tid), indent=2, default=str))
    print("STEP true:", json.dumps(step_session(tid, True), indent=2, default=str))
