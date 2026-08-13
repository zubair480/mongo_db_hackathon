"""CONTRACT BOUNDARY with the retrieval/state-machine owner.

>>> The real contract block was never pasted, so these shapes are PROVISIONAL.
>>> Reconcile field names with your teammate before 1:55. Everything my voice
>>> layer calls goes through KnowledgeStore, so when his seed lands you either
>>> point MockKnowledgeStore at his module or have him implement this ABC.

Two data shapes cross the boundary:

  CoverageGap        — what still needs capturing, prioritized (I READ these)
  ProcedureDoc       — a captured troubleshooting procedure (I WRITE these)

I never touch Mongo, the schema, or the procedure state machine directly.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Optional


# --------------------------------------------------------------------------
# Shapes
# --------------------------------------------------------------------------
@dataclass
class CoverageGap:
    fault_class: str          # stable id, e.g. "tombstoning"  [CONTRACT: gaps[].fault_class]
    priority: int             # higher = ask first             [CONTRACT: gaps[].priority]
    # --- everything below is NOT in the contract's /coverage gaps[] payload ---
    # --- but Phase 2's marquee line needs it. See MISMATCH #3 in the report. ---
    title: str = ""           # human label, e.g. "Tombstoning on 0402 caps"
    frequency: str = ""       # "several times a week", for the interviewer's context
    reason_uncaptured: str = ""  # "engineer skipped it last session"
    source: str = "taxonomy"  # "failed_query" (a real operator got no answer) | "taxonomy"
    station: str = ""         # which station raised it, e.g. "Reflow 2"
    created_at: str = ""      # when the operator failure happened (for "on Tuesday")
    validator_objection: str = ""  # if it bounced from the validator, the specific reason
    # --- carried from his /coverage so the write-back can address the right doc ---
    fault_code: str = ""      # "SP-007"; taxonomy gaps only. ProcedureIn REQUIRES this.
    gap_id: str = ""          # operator_query gaps only
    query_text: str = ""      # operator_query gaps: what the operator actually asked


@dataclass
class Step:
    order: int
    action: str
    decision_criteria: str = ""   # what you look for to confirm/deny at this step
    tools: list = field(default_factory=list)


@dataclass
class Branch:
    condition: str        # "if reflow profile is correct"
    then_action: str      # "pull the stencil and check aperture"
    leads_to: str = ""    # next fault_class or step to escalate to


@dataclass
class ProcedureDoc:
    fault_class: str
    title: str
    equipment: str
    steps: list                       # list[Step]
    decision_criteria: str            # top-level: how you know it's THIS fault
    branches: list                    # list[Branch] — always ≥1 failure branch
    source_engineer: str              # the person captured (engineer OR technician)
    confidence: float                 # extractor's 0..1 self-rated completeness
    role: str = "engineer"            # "engineer" | "technician" — same pipeline
    evidence_quote: str = ""          # verbatim line, for trust
    success_rate: str = ""            # "seven of eight times" — for attribution
    captured_at: str = ""             # ISO date; passed in (no wall-clock here)
    status: str = "captured"          # captured | needs_review | deployable | knowledge_gap
    validator_verdict: Optional[dict] = None
    # CONTRACT: /query returns procedure_id for a stored procedure. fault_class is
    # the taxonomy class; procedure_id is the stored-doc id. They are NOT the same
    # field — keep both. Backend assigns procedure_id on write.
    procedure_id: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


# --------------------------------------------------------------------------
# The interface my layer depends on. Teammate provides the real impl.
# --------------------------------------------------------------------------
class KnowledgeStore(ABC):
    @abstractmethod
    def get_coverage(self) -> list:
        """Return list[CoverageGap], already prioritized (highest first)."""

    @abstractmethod
    def upsert_procedure(self, doc: ProcedureDoc) -> None:
        """Persist a captured/deployable procedure."""

    @abstractmethod
    def mark_knowledge_gap(self, fault_class: str, reason: str) -> None:
        """Send a fault class back to the gap queue so we re-ask next session."""

    @abstractmethod
    def get_procedure(self, fault_class: str) -> Optional[ProcedureDoc]:
        ...


# --------------------------------------------------------------------------
# Mock so the voice layer runs standalone until real seed lands ~1:55.
# --------------------------------------------------------------------------
class MockKnowledgeStore(KnowledgeStore):
    """In-memory stand-in. Realistic SMT fault gaps so demos look real."""

    def __init__(self):
        self._gaps = [
            CoverageGap("tombstoning", 95, title="Tombstoning on 0402 chip caps",
                        frequency="a few times a week", reason_uncaptured="never captured",
                        source="failed_query", station="Reflow 2", created_at="Tuesday"),
            CoverageGap("solder_bridging", 80, title="Solder bridging on fine-pitch QFP",
                        frequency="weekly", reason_uncaptured="never captured"),
            CoverageGap("insufficient_solder", 70, title="Insufficient solder / open joints",
                        frequency="weekly",
                        reason_uncaptured="partial capture last session, no failure branch"),
            CoverageGap("head_in_pillow", 60, title="Head-in-pillow on BGA",
                        frequency="monthly, hard to catch", reason_uncaptured="never captured"),
        ]
        self._procedures = {}

    def get_coverage(self):
        # highest priority first, and only classes not yet deployable
        pending = [g for g in self._gaps
                   if self._procedures.get(g.fault_class, ProcedureDoc(
                       g.fault_class, "", "", [], "", [], "", 0.0)).status != "deployable"]
        return sorted(pending, key=lambda g: g.priority, reverse=True)

    def upsert_procedure(self, doc: ProcedureDoc):
        self._procedures[doc.fault_class] = doc

    def mark_knowledge_gap(self, fault_class: str, reason: str):
        for g in self._gaps:
            if g.fault_class == fault_class:
                g.reason_uncaptured = reason
                g.priority += 5  # nudge it up so we don't forget it
        # ensure it isn't left marked deployable
        if fault_class in self._procedures:
            self._procedures[fault_class].status = "knowledge_gap"

    def get_procedure(self, fault_class: str):
        return self._procedures.get(fault_class)
