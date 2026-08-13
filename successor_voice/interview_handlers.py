"""Interview endpoint handlers — my interrogator behind the contract's
/interview/* shapes. The backend mounts these in one line; it does NOT
reimplement the interview.

    POST /interview/next_question {session_id}
      -> {question, target_fault_class, is_followup, coverage_now}
    POST /interview/answer {session_id, answer_text}
      -> {needs_followup, followup_question, captured, validator_verdict}

Emits procedure_captured / coverage_changed / gap_created on the event bus
(events.py) for the frontend coverage map.
"""
import datetime as dt

from . import interview_agent as ia, extraction, validator, events


def _today():
    return dt.date.today().strftime("%B %Y")


class _Session:
    def __init__(self, gap):
        self.gap = gap
        self.turns = []
        self.pending_question = None
        self.is_followup = False


class InterviewService:
    """Holds per-session state and drives the two endpoints. One instance per
    running interview process; keyed by session_id."""

    def __init__(self, store, source_person="ray", role="engineer"):
        self.store = store
        self.source_person = source_person
        self.role = role
        self.sessions = {}

    # ---- coverage summary for the endpoint payloads ----
    def _coverage_now(self):
        gaps = self.store.get_coverage()
        return {"open_gaps": len(gaps),
                "top": [g.fault_class for g in
                        sorted(gaps, key=ia.effective_priority, reverse=True)[:3]]}

    def _new_session(self, session_id):
        gap = ia.pick_next_gap(self.store.get_coverage())
        st = _Session(gap)
        if gap is not None:
            st.pending_question = ia.build_opening(gap)  # provenance-aware
        self.sessions[session_id] = st
        return st

    # ---- POST /interview/next_question ----
    def next_question(self, session_id):
        st = self.sessions.get(session_id) or self._new_session(session_id)
        if st.gap is None:
            return {"question": None, "target_fault_class": None,
                    "is_followup": False, "coverage_now": self._coverage_now()}
        return {"question": st.pending_question,
                "target_fault_class": st.gap.fault_class,
                "is_followup": st.is_followup,
                "coverage_now": self._coverage_now()}

    # ---- POST /interview/answer ----
    def answer(self, session_id, answer_text):
        st = self.sessions.get(session_id) or self._new_session(session_id)
        if st.gap is None:
            return {"needs_followup": False, "followup_question": None,
                    "captured": False, "validator_verdict": None}

        st.turns.append({"role": "engineer", "text": answer_text})
        question, state, ready = ia.next_question(st.gap, st.turns)

        if not ready:
            st.pending_question = question
            st.is_followup = True
            st.turns.append({"role": "interviewer", "text": question})
            return {"needs_followup": True, "followup_question": question,
                    "captured": False, "validator_verdict": None}

        # capture-ready -> finalize + 2nd-model validator gate
        doc = extraction.finalize(state, st.gap, self.source_person, _today())
        doc.role = self.role  # tag engineer vs technician (same pipeline)
        doc = validator.gate(doc, self.store)
        verdict = doc.validator_verdict
        captured = doc.status == "deployable"

        if captured:
            events.publish("procedure_captured", {
                "fault_class": doc.fault_class, "procedure_id": doc.procedure_id,
                "source": self.source_person, "role": self.role})
            events.publish("coverage_changed", self._coverage_now())
            self.sessions.pop(session_id, None)  # next call picks a new gap
            return {"needs_followup": False, "followup_question": None,
                    "captured": True, "validator_verdict": verdict}

        # rejected -> objection-targeted followup, gap stays with objection
        objection = _objection_text(verdict)
        events.publish("coverage_changed", self._coverage_now())
        followup = ia.objection_probe(st.gap, objection)
        st.pending_question = followup
        st.is_followup = True
        st.turns.append({"role": "interviewer", "text": followup})
        return {"needs_followup": True, "followup_question": followup,
                "captured": False, "validator_verdict": verdict}


def _objection_text(verdict) -> str:
    if not verdict:
        return "the procedure was incomplete"
    if verdict.get("safety_flags"):
        return "; ".join(verdict["safety_flags"])
    if verdict.get("missing"):
        return "; ".join(verdict["missing"])
    return verdict.get("reasoning", "the procedure was incomplete")
