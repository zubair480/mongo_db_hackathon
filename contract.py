"""
contract.py — THE canonical API contract for Successor.

Frozen shapes the whole team codes against. Request bodies are validated by these
Pydantic models; responses are documented here and returned as dicts by app.py.

  POST /retrieve        {station_id, query_text, board_rev}
      -> {procedure_id, steps[], confidence, source_engineer, success_rate,
          match_debug{keyword_hits, vector_score, rerank_score}}
      or {gap_created, gap_id, fault_class_guess}

  POST /session/start   {procedure_id, station_id, operator_id} -> {thread_id, first_step}
  POST /session/step    {thread_id, step_index, worked} -> {next_step, branch_taken, done}
  GET  /session/{id}    -> full checkpoint state

  GET  /coverage        -> {captured, total, by_station{}, gaps[{fault_class, priority, origin}]}
  GET  /stations
  GET  /health

  POST /interview/next_question {session_id}
      -> {question, target_fault_class, is_followup, coverage_now}
  POST /interview/answer        {session_id, answer_text}
      -> {needs_followup, followup_question, captured: "pending"|true|false}
  POST /procedures      (validator writes back async)
  WS   /stream          events: procedure_captured, coverage_changed, gap_created, fix_confirmed
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class ProcedureStep(BaseModel):
    index: int
    instruction: str
    decision_criteria: Optional[str] = None
    on_fail_goto: Optional[int] = None


# ---- POST /retrieve -------------------------------------------------------- #
class RetrieveRequest(BaseModel):
    query_text: str = Field(..., description="Operator's free-text symptom description.")
    station_id: Optional[str] = None
    board_rev: Optional[str] = None
    top_k: int = 5


class MatchDebug(BaseModel):
    keyword_hits: int
    vector_score: Optional[float] = None
    rerank_score: float
    # extra signals surfaced for the stage demo / debugging
    text_score: Optional[float] = None
    recency_decay: Optional[float] = None
    final_score: Optional[float] = None


# Success response: procedure + provenance + match_debug.
# Gap response:     {gap_created: true, gap_id, fault_class_guess}.
# app.py returns one or the other as a dict.


# ---- /session/* ------------------------------------------------------------ #
class SessionStartRequest(BaseModel):
    procedure_id: str
    station_id: Optional[str] = None
    operator_id: Optional[str] = None
    thread_id: Optional[str] = Field(default=None, description="Omit to mint one.")


class SessionStepRequest(BaseModel):
    thread_id: str
    step_index: Optional[int] = Field(default=None, description="Step the operator is answering for.")
    worked: bool


# ---- read models ----------------------------------------------------------- #
class Station(BaseModel):
    station_id: str
    name: str
    equipment_model: str


# ---- interview (Roshni) ---------------------------------------------------- #
class InterviewNextRequest(BaseModel):
    session_id: str


class InterviewAnswerRequest(BaseModel):
    session_id: str
    answer_text: str


# ---- POST /procedures (validator writeback) -------------------------------- #
class ProcedureIn(BaseModel):
    fault_code: str
    fault_name: Optional[str] = None
    station_id: Optional[str] = None
    engineer: str = "Ray Delgado"
    symptom: str
    steps: list[ProcedureStep] = Field(default_factory=list)
    decision_criteria: Optional[str] = None
    failure_branch: Optional[str] = None


class HealthResponse(BaseModel):
    ok: bool
    db: str
    collections: dict[str, int]


CONTRACT = {
    "POST /retrieve": "RetrieveRequest -> hit{procedure_id,steps,confidence,source_engineer,success_rate,match_debug} | gap{gap_created,gap_id,fault_class_guess}",
    "POST /session/start": "SessionStartRequest -> {thread_id, first_step}",
    "POST /session/step": "SessionStepRequest -> {next_step, branch_taken, done}",
    "GET  /session/{id}": "-> full checkpoint state",
    "GET  /coverage": "-> {captured,total,by_station,gaps[{fault_class,priority,origin}]}",
    "GET  /stations": "-> [Station]",
    "GET  /health": "-> HealthResponse",
    "POST /interview/next_question": "{session_id} -> {question,target_fault_class,is_followup,coverage_now}",
    "POST /interview/answer": "{session_id,answer_text} -> {needs_followup,followup_question,captured}",
    "POST /procedures": "ProcedureIn -> {status,procedure_id} (validator writeback async)",
    "WS   /stream": "events: procedure_captured, coverage_changed, gap_created, fix_confirmed",
}
