"""Offline smoke test — verifies interrogation, gate, consent, the HTTP seam,
the interview handlers, Phase 2 gap logic, and Phase 3 resilience — all with
ZERO network. LLM phrasing/extraction is stubbed or falls back deterministically.

Run against the LIVE backend instead by setting BACKEND_URL and swapping
FakeTransport for HttpTransport in the marked section (that run must happen on
the venue box — this sandbox can't reach your server).
"""
import time

from successor_voice import interview_agent as ia
from successor_voice import extraction, validator, consent, deployment_voice as dv
from successor_voice import events, interview_handlers as ih
from successor_voice.contracts import ProcedureDoc, MockKnowledgeStore
from successor_voice.backend_client import BackendClient
from successor_voice.fake_backend import FakeTransport
from successor_voice.http_store import HttpKnowledgeStore
from successor_voice.resilience import guard, Deadline

ok = fail = 0


def check(name, cond):
    global ok, fail
    if cond:
        ok += 1; print(f"  PASS  {name}")
    else:
        fail += 1; print(f"  FAIL  {name}")


print("--- interrogation logic ---")
check("interject on bare action", ia.should_interject("I just swap the feeder") is not None)
check("no interject when criterion present",
      ia.should_interject("if the paste reads over 200 microns I swap the feeder") is None)
check("hole: no steps -> first_step", ia._find_hole({"steps": []})[0] == ia.FIRST_STEP)
check("hole: step missing criteria",
      ia._find_hole({"steps": [{"action": "check feeder", "decision_criteria": ""}]})[0]
      == ia.STEP_CRITERIA)
check("hole: missing top criteria",
      ia._find_hole({"steps": [{"action": "a", "decision_criteria": "x"}],
                     "decision_criteria": ""})[0] == ia.TOP_CRITERIA)
check("hole: missing branch",
      ia._find_hole({"steps": [{"action": "a", "decision_criteria": "x"}],
                     "decision_criteria": "y", "branches": []})[0] == ia.FAILURE_BRANCH)
check("hole: complete -> done",
      ia._find_hole({"steps": [{"action": "a", "decision_criteria": "x"}],
                     "decision_criteria": "y", "branches": [{"condition": "c"}]})[0] == ia.DONE)
check("capture_ready false without branch",
      not extraction.capture_ready({"steps": [{"action": "a"}],
                                    "decision_criteria": "y", "branches": []}))
check("capture_ready true when complete",
      extraction.capture_ready({"steps": [{"action": "a"}], "decision_criteria": "y",
                                "branches": [{"condition": "c"}]}))

print("\n--- Phase 2: gap provenance + priority boost (REAL backend shapes) ---")
store = HttpKnowledgeStore(BackendClient(FakeTransport()))
gaps = store.get_coverage()
# his `origin` -> my `source`, his "operator_query" -> my "failed_query"
check("origin->source vocabulary translated",
      any(g.source == "failed_query" for g in gaps))
check("taxonomy gaps keep taxonomy source",
      any(g.source == "taxonomy" for g in gaps))
picked = ia.pick_next_gap(gaps)
check("operator_query gap comes back FIRST", picked.source == "failed_query")
check("no provenance line for taxonomy gap",
      ia.provenance_line(next(g for g in gaps if g.source == "taxonomy")) == "")

# KNOWN BLOCKED: /coverage sends no station_name or created_at on operator_query
# gaps, so the marquee line cannot be spoken from live data yet.
check("BLOCKED(backend): marquee line silent without station/created_at",
      ia.provenance_line(picked) == "")
# ...and proves it lights up the moment those two fields land.
prov = HttpKnowledgeStore(BackendClient(FakeTransport(with_provenance=True)))
pgap = ia.pick_next_gap(prov.get_coverage())
line = ia.provenance_line(pgap)
check("marquee line works once backend adds the two fields",
      "Reflow 2" in line and "Tuesday" in line)

print("\n--- HTTP seam (client <-> contract-faithful fake) ---")
doc = ProcedureDoc("SB-002", "Bridging", "line-3", [{"order": 1, "action": "a"}],
                   "crit", [{"condition": "c", "then_action": "d"}], "chen",
                   confidence=0.8, status="deployable")
store.upsert_procedure(doc)
check("upsert returns his procedure_id", doc.procedure_id == "proc_sb_002")
check("captured fault class drops out of gaps",
      all(g.fault_code != "SB-002" for g in store.get_coverage()))
# BACKEND ASK: no gap-return endpoint. Must report persisted=False loudly and
# still let the interview continue — never claim it landed in Atlas.
_res = store.mark_knowledge_gap("HP-004", "no failure branch")
check("BLOCKED(backend): gap-return reports persisted=False, does not crash",
      _res.get("persisted") is False and _res.get("backend_ask") == "POST /gaps")

print("\n--- interview handlers (my brain behind /interview/*) ---")
captured_events = []
events.subscribe(lambda ev, p: captured_events.append(ev))
svc = ih.InterviewService(HttpKnowledgeStore(BackendClient(FakeTransport())),
                          source_person="chen", role="engineer")
nq = svc.next_question("s1")
check("next_question returns contract shape",
      set(nq) == {"question", "target_fault_class", "is_followup", "coverage_now"})
check("first question targets the boosted gap", nq["target_fault_class"] == "tombstoning")

# stub extraction to yield a COMPLETE procedure, and force validator PASS
_complete = {"steps": [{"order": 1, "action": "check ramp", "decision_criteria": "over 2.5C/s"}],
             "decision_criteria": "only 0402s tombstone", "branches": [{"condition": "if clean ramp",
             "then_action": "check draft"}], "evidence_quote": "q", "success_rate": "7 of 8",
             "equipment": "reflow", "missing": []}
extraction.extract_state = lambda turns, gap: _complete
validator.validate = lambda d: {"verdict": "pass", "safety_flags": [], "missing": [],
                                "reasoning": "ok", "validator_model": "stub"}
ans = svc.answer("s1", "you pull the profile and check the ramp, over 2.5 a second it stands up, "
                       "if the ramp's clean check placement, and if that fails look for a draft")
check("answer captures when procedure complete + validator passes", ans["captured"] is True)
check("validator_verdict returned on answer", ans["validator_verdict"]["verdict"] == "pass")
check("procedure_captured emitted on WS", "procedure_captured" in captured_events)

# rejection path -> objection-targeted followup
svc2 = ih.InterviewService(HttpKnowledgeStore(BackendClient(FakeTransport())))
svc2.next_question("s2")
validator.validate = lambda d: {"verdict": "fail", "safety_flags": [],
                                "missing": ["no decision criteria on step 2"],
                                "reasoning": "vague", "validator_model": "stub"}
ans2 = svc2.answer("s2", "some vague answer")
check("rejection -> needs_followup", ans2["needs_followup"] is True)
check("followup targets the objection",
      "decision criteria" in (ans2["followup_question"] or "").lower())

print("\n--- Phase 3: resilience fallbacks ---")
check("guard returns fallback on exception",
      guard(lambda: 1 / 0, "FALLBACK", label="boom") == "FALLBACK")
# phrasing falls back to a deterministic template when the LLM is unreachable
# (no OPENROUTER_API_KEY here -> chat() raises -> guard supplies template)
from successor_voice.contracts import CoverageGap
extraction.extract_state = lambda turns, gap: {"steps": [], "decision_criteria": "", "branches": []}
q, state, ready = ia.next_question(CoverageGap("tombstoning", 70, title="Tombstoning"),
                                   [{"role": "engineer", "text": "I check the feeder"}])
check("next_question survives dead LLM (template fallback)", isinstance(q, str) and len(q) > 0)
check("opening survives dead LLM",
      isinstance(ia.build_opening(CoverageGap("x", 1, title="X")), str))

print("\n--- consent + attribution + <2s live mute ---")
check("attribution format",
      dv.build_attribution("chen", "March 2024", "seven of eight times")
      == "Chen, captured March 2024, this worked seven of eight times.")
ledger = consent.ConsentLedger()
ledger.grant("chen", "VOICE123", scope="line-3 only", granted_at="March 2024")
dv.el.synthesize = lambda text, voice_id, **k: b"FAKEAUDIO"
proc = {"source_engineer": "chen", "captured_at": "March 2024", "success_rate": "7 of 8"}
check("consent active -> audio present", dv.deliver("x", proc, ledger).audio == b"FAKEAUDIO")
d = Deadline()
ledger.revoke("chen", revoked_at="today")
muted = dv.deliver("do the thing", proc, ledger)
check("revoked -> audio muted in <2s", muted.audio is None and d.elapsed() < 2.0)
check("revoked -> text preserved", "do the thing" in muted.text)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
