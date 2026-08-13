"""
app.py — FastAPI surface for Successor (canonical contract, see contract.py).

Run (cmd.exe, from project root):
    uvicorn app:app --reload   REM needs .env with MONGODB_URI (+ FIREWORKS_API_KEY)

No UI here (teammate). Interview endpoints are functional STUBS (Roshni owns the
real agent). Everything else is live.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import BackgroundTasks, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

import contract as C
from db.embeddings import embed
from db.mongo import COLLECTIONS, get_db
from graph.procedure_graph import get_session, start_session, step_session
from retrieval.hybrid import hybrid_retrieve

app = FastAPI(title="Successor — Retrieval + Execution Core", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


# --------------------------------------------------------------------------- #
# WS /stream — tiny thread-safe event bus (emit works from sync endpoints too)
# --------------------------------------------------------------------------- #
class EventBus:
    def __init__(self):
        self.active: set[WebSocket] = set()
        self.queue: asyncio.Queue = asyncio.Queue()
        self._loop = None

    async def start(self):
        self._loop = asyncio.get_event_loop()
        asyncio.create_task(self._drain())

    async def _drain(self):
        while True:
            evt = await self.queue.get()
            for ws in list(self.active):
                try:
                    await ws.send_json(evt)
                except Exception:
                    self.active.discard(ws)

    def emit(self, event: str, payload: dict | None = None):
        evt = {"event": event, "payload": payload or {},
               "ts": datetime.now(timezone.utc).isoformat()}
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self.queue.put_nowait, evt)

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)


bus = EventBus()


@app.on_event("startup")
async def _startup():
    await bus.start()


@app.websocket("/stream")
async def stream(ws: WebSocket):
    await bus.connect(ws)
    await ws.send_json({"event": "connected", "payload": {"streams": [
        "procedure_captured", "coverage_changed", "gap_created", "fix_confirmed"]}})
    try:
        while True:
            await ws.receive_text()  # keepalive; we don't act on inbound
    except WebSocketDisconnect:
        bus.disconnect(ws)


# --------------------------------------------------------------------------- #
# Basics
# --------------------------------------------------------------------------- #
@app.get("/health", response_model=C.HealthResponse)
def health():
    db = get_db()
    return {"ok": True, "db": db.name,
            "collections": {n: db[n].estimated_document_count() for n in COLLECTIONS}}


@app.get("/stations", response_model=list[C.Station])
def stations():
    db = get_db()
    return [{"station_id": s["_id"], "name": s["name"], "equipment_model": s["equipment_model"]}
            for s in db.stations.find().sort("_id", 1)]


# --------------------------------------------------------------------------- #
# POST /retrieve  (hybrid + gap loop)
# --------------------------------------------------------------------------- #
@app.post("/retrieve")
def retrieve(req: C.RetrieveRequest):
    db = get_db()
    res = hybrid_retrieve(symptom=req.query_text, station_id=req.station_id,
                          board_rev=req.board_rev, top_k=req.top_k, db=db)

    if res["gap_created"]:
        # THE GAP LOOP: operator asked something we couldn't answer. Include
        # station_name + created_at so Swetha's queue + Roshni's agent get them.
        gdoc = db.knowledge_gaps.find_one({"_id": ObjectId(res["gap_id"])}) if res["gap_id"] else None
        station_name = (gdoc or {}).get("station_name") or ""
        created_at = (gdoc or {}).get("created_at")
        bus.emit("gap_created", {"gap_id": res["gap_id"], "query_text": req.query_text,
                                 "fault_class_guess": res["fault_class_guess"],
                                 "station_name": station_name,
                                 "created_at": created_at.isoformat() if created_at else None})
        bus.emit("coverage_changed", {"reason": "gap_created"})
        return {"gap_created": True, "gap_id": res["gap_id"],
                "fault_class_guess": res["fault_class_guess"],
                "station_name": station_name,
                "created_at": created_at.isoformat() if created_at else None}

    top = res["matches"][0]
    proc = db.procedures.find_one({"_id": top["procedure_id"]}, {"steps": 1}) or {}
    d = top["match_debug"]
    return {
        "procedure_id": top["procedure_id"],
        "fault_code": top["fault_code"],
        "fault_name": top["fault_name"],
        "station_name": top["station_name"],
        "steps": proc.get("steps", []),
        "confidence": top["confidence"],
        "source_engineer": top["engineer"],
        "success_rate": top["success_rate"],
        "match_debug": {
            "keyword_hits": d["keyword_hits"],
            "vector_score": d["vector_score"],
            "rerank_score": d["rerank_score"],
            "text_score": d["text_score"],
            "recency_decay": d["recency_decay"],
            "final_score": d["final_score"],
        },
        # remaining ranked candidates (handy for the UI), gap flag explicit
        "gap_created": False,
        "alternatives": [{"procedure_id": m["procedure_id"], "fault_name": m["fault_name"],
                          "confidence": m["confidence"]} for m in res["matches"][1:]],
    }


# --------------------------------------------------------------------------- #
# /session/*  (LangGraph one-step-at-a-time executor)
# --------------------------------------------------------------------------- #
@app.post("/session/start")
def session_start(req: C.SessionStartRequest):
    try:
        st = start_session(req.procedure_id, req.thread_id, req.operator_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"thread_id": st["thread_id"], "first_step": st["current_step"],
            "procedure_id": st["procedure_id"], "fault_name": st["fault_name"],
            "total_steps": st["total_steps"], "status": st["status"]}


@app.post("/session/step")
def session_step(req: C.SessionStepRequest):
    try:
        st = step_session(req.thread_id, req.worked)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    done = st["status"] != "in_progress"
    if req.worked and st["status"] == "resolved":
        # a step the operator confirmed worked -> log + broadcast a confirmed fix
        get_db().fix_attempts.insert_one({
            "procedure_id": st["procedure_id"], "worked": True,
            "operator": None, "ts": datetime.now(timezone.utc), "source": "session"})
        bus.emit("fix_confirmed", {"thread_id": req.thread_id,
                                   "procedure_id": st["procedure_id"]})
    return {
        "thread_id": req.thread_id,
        "next_step": st["current_step"],
        "branch_taken": "fallback" if not req.worked else "resolved",
        "on_alternate_path": st["on_alternate_path"],
        "done": done,
        "status": st["status"],
        "step_number": st["step_number"],
        "total_steps": st["total_steps"],
    }


@app.get("/session/{thread_id}")
def session_get(thread_id: str):
    st = get_session(thread_id)
    if st is None:
        raise HTTPException(status_code=404, detail=f"no session for {thread_id}")
    return st


# --------------------------------------------------------------------------- #
# GET /coverage  (operator_query gaps first — the theme-proof ordering)
# --------------------------------------------------------------------------- #
@app.get("/coverage")
def coverage():
    db = get_db()
    total = db.fault_classes.count_documents({})
    captured = db.fault_classes.count_documents({"captured": True})

    by_station: dict[str, dict] = {}
    for s in db.stations.find():
        sid = s["_id"]
        t = db.fault_classes.count_documents({"station_id": sid})
        c = db.fault_classes.count_documents({"station_id": sid, "captured": True})
        by_station[s["name"]] = {"captured": c, "total": t}

    def _station_name(g):
        nm = g.get("station_name")
        if not nm and g.get("station_id"):
            s = db.stations.find_one({"_id": g["station_id"]})
            nm = s["name"] if s else g["station_id"]
        return nm or ""

    def _iso(ts):
        return ts.isoformat() if ts else None

    gaps = []
    # 1) operator_query gaps (someone asked, we couldn't answer) — priority boosted.
    #    station_name + created_at let the interview agent say the provenance line.
    for g in db.knowledge_gaps.find({"status": "open"}).sort("priority", -1):
        guess = g.get("fault_class_guess") or {}
        gaps.append({"fault_class": guess.get("fault_name") or g.get("query_text"),
                     "priority": g.get("priority", 100), "origin": "operator_query",
                     "station_name": _station_name(g), "created_at": _iso(g.get("created_at")),
                     "query_text": g.get("query_text"), "gap_id": str(g["_id"])})
    # 2) taxonomy gaps (uncaptured fault classes) — lower priority
    for f in db.fault_classes.find({"captured": False}).sort("fault_code", 1):
        gaps.append({"fault_class": f["name"], "priority": 10, "origin": "taxonomy",
                     "station_name": f["station_name"], "created_at": None,
                     "fault_code": f["fault_code"]})

    return {"captured": captured, "total": total,
            "coverage_pct": round(100.0 * captured / total, 1) if total else 0.0,
            "by_station": by_station, "gaps": gaps}


# --------------------------------------------------------------------------- #
# Interview endpoints — STUBS (real coverage numbers). The full interview mount
# (successor_voice + interview_mount + interview_hardening) exists in the repo and
# works, but the strict validator gate does not reliably PASS on the available
# open models, so we do NOT gamble a live capture on stage. The capture beat uses
# Roshni's scripted run_demo.py playback. Core stays decoupled from the voice
# package so nothing can break the fallback demo. See HANDOFF for how to re-enable.
# --------------------------------------------------------------------------- #
def _coverage_now(db) -> dict:
    total = db.fault_classes.count_documents({})
    captured = db.fault_classes.count_documents({"captured": True})
    return {"captured": captured, "total": total,
            "pct": round(100.0 * captured / total, 1) if total else 0.0}


@app.post("/interview/next_question")
def interview_next(req: C.InterviewNextRequest):
    db = get_db()
    g = db.knowledge_gaps.find_one({"status": "open"}, sort=[("priority", -1)])
    if g:
        guess = g.get("fault_class_guess") or {}
        fc = guess.get("fault_name") or g.get("query_text")
        station = g.get("station_name") or ""
        when = f" on {g['created_at'].strftime('%A')}" if g.get("created_at") else ""
        q = (f"Someone on {station} asked about '{fc}'{when} and we couldn't answer. "
             f"Walk me through how you diagnose and fix it — what do you check first?")
        return {"question": q, "target_fault_class": guess.get("fault_code") or fc,
                "is_followup": False, "coverage_now": _coverage_now(db), "done": False}
    target = db.fault_classes.find_one({"captured": False}, sort=[("fault_code", 1)])
    if not target:
        return {"question": None, "target_fault_class": None, "is_followup": False,
                "coverage_now": _coverage_now(db), "done": True}
    q = (f"Walk me through how you diagnose and fix '{target['name']}' on the "
         f"{target['station_name']}. What do you check first?")
    return {"question": q, "target_fault_class": target["fault_code"],
            "is_followup": False, "coverage_now": _coverage_now(db), "done": False}


@app.post("/interview/answer")
def interview_answer(req: C.InterviewAnswerRequest):
    short = len(req.answer_text.split()) < 25
    return {
        "needs_followup": short,
        "followup_question": ("Add the decision criteria and one failure branch — "
                              "what do you do when that first fix doesn't hold?")
                             if short else None,
        "captured": "pending",
    }


# --------------------------------------------------------------------------- #
# POST /procedures — validator writes back async (BackgroundTasks).
# --------------------------------------------------------------------------- #
def _writeback_procedure(doc: dict, emit: bool = True):
    db = get_db()
    fc = db.fault_classes.find_one({"fault_code": doc["fault_code"]})
    station_id = doc.get("station_id") or (fc or {}).get("station_id")
    proc_id = f"proc_{doc['fault_code'].lower().replace('-', '_')}"
    full = {
        "_id": proc_id,
        "fault_class_id": (fc or {}).get("_id"),
        "fault_code": doc["fault_code"],
        "fault_name": doc.get("fault_name") or (fc or {}).get("name"),
        "station_id": station_id,
        "station_name": (fc or {}).get("station_name"),
        "equipment_model": (fc or {}).get("equipment_model"),
        "component_names": (fc or {}).get("component_names", []),
        "board_rev": (fc or {}).get("board_rev"),
        "engineer": doc.get("engineer", "Mei Chen"),
        "symptom": doc["symptom"],
        "symptom_embedding": embed(doc["symptom"], kind="document"),
        "steps": doc.get("steps", []),
        "decision_criteria": doc.get("decision_criteria"),
        "failure_branch": doc.get("failure_branch"),
        "success_count": 0, "attempt_count": 0,
        "created_at": datetime.now(timezone.utc),
    }
    db.procedures.replace_one({"_id": proc_id}, full, upsert=True)
    if fc:
        db.fault_classes.update_one({"_id": fc["_id"]}, {"$set": {"captured": True}})
    # resolve any operator_query gaps that guessed this fault
    db.knowledge_gaps.update_many(
        {"status": "open", "fault_class_guess.fault_code": doc["fault_code"]},
        {"$set": {"status": "resolved"}})
    if emit:
        bus.emit("procedure_captured", {"procedure_id": proc_id, "fault_code": doc["fault_code"]})
        bus.emit("coverage_changed", {"reason": "procedure_captured"})


@app.post("/procedures")
def create_procedure(doc: C.ProcedureIn, background: BackgroundTasks):
    background.add_task(_writeback_procedure, doc.model_dump())
    return {"status": "validating", "fault_code": doc.fault_code,
            "procedure_id": f"proc_{doc.fault_code.lower().replace('-', '_')}"}


# --------------------------------------------------------------------------- #
# ABLATION — /demo/wipe + /demo/restore (the "remove Mei, watch it fail" demo)
# --------------------------------------------------------------------------- #
@app.post("/demo/wipe")
def demo_wipe():
    db = get_db()
    t0 = time.perf_counter()
    docs = list(db.procedures.find({}))
    if docs:
        db.procedures_backup.delete_many({})
        db.procedures_backup.insert_many(docs)
        db.procedures.delete_many({})
    dt = round(time.perf_counter() - t0, 3)
    bus.emit("coverage_changed", {"reason": "demo_wipe"})
    return {"wiped": len(docs), "backup": "procedures_backup", "seconds": dt}


@app.post("/demo/restore")
def demo_restore():
    db = get_db()
    t0 = time.perf_counter()
    docs = list(db.procedures_backup.find({}))
    if docs:
        db.procedures.delete_many({})
        db.procedures.insert_many(docs)
        db.procedures_backup.delete_many({})
    dt = round(time.perf_counter() - t0, 3)
    bus.emit("coverage_changed", {"reason": "demo_restore"})
    return {"restored": len(docs), "seconds": dt}


@app.get("/contract")
def contract_summary():
    return C.CONTRACT
