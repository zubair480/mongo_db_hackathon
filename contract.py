"""
contract.py — THE API CONTRACT for Successor.

This is the single source of truth the UI + interview teammates code against.
Every FastAPI route in app.py imports its request/response models from here.

NOTE: The original prompt referenced "[paste the contract block]" but the block
was never pasted. This contract is designed to match the four core components:
  1. schema/indexes   -> (infra, no endpoint)
  2. seed             -> read endpoints for stations / fault taxonomy / coverage
  3. hybrid retrieval -> POST /retrieve
  4. procedure graph  -> POST /session/start, POST /session/step, GET /session/{id}

If your real contract differs, change ONLY this file + the route glue in app.py.
The retrieval + graph cores do not depend on these shapes.
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
# Shared primitives
# --------------------------------------------------------------------------- #
class ProcedureStep(BaseModel):
    index: int
    instruction: str
    decision_criteria: Optional[str] = None
    # If this step fails, jump to this step index on the alternate path.
    on_fail_goto: Optional[int] = None


class ProcedureSummary(BaseModel):
    procedure_id: str
    fault_code: str
    fault_name: str
    station_name: str
    equipment_model: str
    engineer: str
    success_rate: float = Field(..., ge=0.0, le=1.0)
    attempts: int


# --------------------------------------------------------------------------- #
# 3. Hybrid retrieval  ->  POST /retrieve
# --------------------------------------------------------------------------- #
class RetrieveRequest(BaseModel):
    symptom: str = Field(..., description="Free-text symptom description from the operator.")
    fault_code: Optional[str] = None
    equipment_model: Optional[str] = None
    component_names: list[str] = Field(default_factory=list)
    station_id: Optional[str] = None
    board_rev: Optional[str] = None
    top_k: int = 5


class MatchDebug(BaseModel):
    """Shows which retrieval path contributed what to the final rank."""
    text_rank: Optional[int] = None
    text_score: Optional[float] = None
    vector_rank: Optional[int] = None
    vector_score: Optional[float] = None
    rerank_score: float
    success_rate: float
    recency_decay: float
    final_score: float


class RetrieveMatch(BaseModel):
    procedure_id: str
    fault_code: str
    fault_name: str
    station_name: str
    equipment_model: str
    engineer: str
    symptom: str
    match_debug: MatchDebug


class RetrieveResponse(BaseModel):
    query: str
    matches: list[RetrieveMatch] = Field(default_factory=list)
    # Set when the best match is below threshold -> coverage gap recorded.
    gap_created: bool = False
    gap_id: Optional[str] = None
    threshold: float


# --------------------------------------------------------------------------- #
# 4. Procedure execution graph  ->  /session/*
# --------------------------------------------------------------------------- #
class SessionStartRequest(BaseModel):
    procedure_id: str
    thread_id: Optional[str] = Field(
        default=None,
        description="Repair-session id. Omit to have the server mint one.",
    )
    operator: Optional[str] = None


class SessionStepRequest(BaseModel):
    thread_id: str
    worked: bool = Field(..., description="Did the operator report the last step worked?")


class SessionState(BaseModel):
    thread_id: str
    procedure_id: str
    fault_name: str
    status: Literal["in_progress", "resolved", "failed", "exhausted"]
    current_step: Optional[ProcedureStep] = None
    step_number: int
    total_steps: int
    on_alternate_path: bool = False
    history: list[dict[str, Any]] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# 2. Seed-backed read models
# --------------------------------------------------------------------------- #
class Station(BaseModel):
    station_id: str
    name: str
    equipment_model: str


class CoverageReport(BaseModel):
    total_fault_classes: int
    captured: int
    uncaptured: int
    coverage_pct: float
    captured_engineer: str
    gaps: list[dict[str, Any]] = Field(default_factory=list)


class HealthResponse(BaseModel):
    ok: bool
    db: str
    collections: dict[str, int]


# --------------------------------------------------------------------------- #
# Human-readable contract summary (handy for the UI teammate)
# --------------------------------------------------------------------------- #
CONTRACT = {
    "POST /retrieve": "RetrieveRequest -> RetrieveResponse (hybrid search + gap detection)",
    "POST /session/start": "SessionStartRequest -> SessionState (first step only)",
    "POST /session/step": "SessionStepRequest -> SessionState (advances ONE step)",
    "GET  /session/{thread_id}": "-> SessionState (resume-safe, survives process kill)",
    "GET  /stations": "-> list[Station]",
    "GET  /coverage": "-> CoverageReport (captured vs gaps)",
    "GET  /health": "-> HealthResponse",
    "POST /interview/*": "STUB — owned by interview teammate",
}
