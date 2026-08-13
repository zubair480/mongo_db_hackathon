"""
app.py — FastAPI surface for Successor's retrieval + execution core.

Run (cmd.exe, from project root):
    set MONGODB_URI=mongodb+srv://user:pass@cluster.xxxx.mongodb.net/
    uvicorn app:app --reload

Routes are the ones declared in contract.py. Interview endpoints are STUBBED
(owned by a teammate). No UI here (owned by a teammate).
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import contract as C
from db.mongo import COLLECTIONS, get_db
from graph.procedure_graph import get_session, start_session, step_session
from retrieval.hybrid import hybrid_retrieve

app = FastAPI(title="Successor — Retrieval + Execution Core", version="1.0.0")

# UI teammate runs on a different origin during the hackathon.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=C.HealthResponse)
def health():
    db = get_db()
    counts = {name: db[name].estimated_document_count() for name in COLLECTIONS}
    return {"ok": True, "db": db.name, "collections": counts}


@app.get("/stations", response_model=list[C.Station])
def stations():
    db = get_db()
    return [
        {"station_id": s["_id"], "name": s["name"], "equipment_model": s["equipment_model"]}
        for s in db.stations.find().sort("_id", 1)
    ]


@app.get("/coverage", response_model=C.CoverageReport)
def coverage():
    db = get_db()
    total = db.fault_classes.count_documents({})
    captured = db.fault_classes.count_documents({"captured": True})
    gaps = [
        {"fault_code": f["fault_code"], "name": f["name"],
         "station_name": f["station_name"], "equipment_model": f["equipment_model"]}
        for f in db.fault_classes.find({"captured": False}).sort("fault_code", 1)
    ]
    return {
        "total_fault_classes": total,
        "captured": captured,
        "uncaptured": total - captured,
        "coverage_pct": round(100.0 * captured / total, 1) if total else 0.0,
        "captured_engineer": "Ray Delgado",
        "gaps": gaps,
    }


@app.post("/retrieve", response_model=C.RetrieveResponse)
def retrieve(req: C.RetrieveRequest):
    return hybrid_retrieve(
        symptom=req.symptom,
        fault_code=req.fault_code,
        equipment_model=req.equipment_model,
        component_names=req.component_names,
        station_id=req.station_id,
        board_rev=req.board_rev,
        top_k=req.top_k,
    )


@app.post("/session/start", response_model=C.SessionState)
def session_start(req: C.SessionStartRequest):
    try:
        return start_session(req.procedure_id, req.thread_id, req.operator)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/session/step", response_model=C.SessionState)
def session_step(req: C.SessionStepRequest):
    try:
        return step_session(req.thread_id, req.worked)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/session/{thread_id}", response_model=C.SessionState)
def session_get(thread_id: str):
    view = get_session(thread_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"no session for {thread_id}")
    return view


# --------------------------------------------------------------------------- #
# STUBS — owned by teammates. Present so the contract is complete.
# --------------------------------------------------------------------------- #
@app.post("/interview/start")
@app.post("/interview/turn")
def interview_stub():
    raise HTTPException(status_code=501, detail="Interview agent owned by a teammate (stub).")


@app.get("/contract")
def contract_summary():
    return C.CONTRACT
