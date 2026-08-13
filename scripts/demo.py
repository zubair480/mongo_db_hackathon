"""
scripts/demo.py — Successor fallback stage demo. LIVE ATLAS ONLY.

Runs the whole story end to end with nothing but a MongoDB Atlas connection:
no FastAPI server, no UI, no ElevenLabs, no websocket. This is what you run on
stage if the UI or the voice layer dies.

    cd C:\\Users\\zubai\\Desktop\\jobs\\mongo_db_hackathon
    python scripts\\demo.py

Beats:
  1  retrieve a captured fault  -> one step + match_debug
  2  session: advance two steps, a worked=false shows the branch taken
  3  simulate a process kill     -> resume the exact checkpoint from Atlas
  4  wipe Mei's knowledge        -> same query fails honestly + writes a gap
  5  restore                     -> same query works again
"""

from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.mongo import get_db                              # noqa: E402
from retrieval.hybrid import hybrid_retrieve, GAP_THRESHOLD  # noqa: E402
import graph.procedure_graph as pg                       # noqa: E402

QUERY = "solder bridges shorting across the fine pitch QFN pins right after printing"
LINE = "=" * 70


def beat(n, title):
    print(f"\n{LINE}\nBEAT {n}  {title}\n{LINE}")


def show_debug(d):
    print(f"      match_debug: keyword_hits={d['keyword_hits']} "
          f"vector_score={d['vector_score']} rerank_score={d['rerank_score']} "
          f"final_score={d['final_score']}")


def retrieve_query(db):
    return hybrid_retrieve(symptom=QUERY, db=db, top_k=5)


def main():
    db = get_db()
    print(f"\nSUCCESSOR -- live Atlas demo   (db='{db.name}', gap_threshold={GAP_THRESHOLD})")

    # -- BEAT 1 : retrieve ---------------------------------------------------- #
    beat(1, "RETRIEVE  (hybrid keyword + vector)")
    res = retrieve_query(db)
    top = res["matches"][0]
    proc = db.procedures.find_one({"_id": top["procedure_id"]})
    print(f"  operator asks: \"{QUERY}\"")
    print(f"  -> {top['fault_code']}  {top['fault_name']}  ({top['station_name']})")
    print(f"     source_engineer: {top['engineer']}   "
          f"confidence: {top['confidence']}   success_rate: {top['success_rate']}")
    show_debug(top["match_debug"])
    expected_code = top["fault_code"]   # what a fully-indexed retrieval should return
    print(f"  first step Mei gives the operator (one at a time, never the whole sheet):")
    print(f"      STEP 1: {proc['steps'][0]['instruction']}")

    # -- BEAT 2 : guided execution ------------------------------------------- #
    beat(2, "GUIDED EXECUTION  (one step at a time; worked=false takes the branch)")
    thread_id = "stagedemo-" + str(int(time.time()))
    st = pg.start_session(top["procedure_id"], thread_id=thread_id, operator="op_stage")
    print(f"  session {thread_id} started at step {st['step_number']}/{st['total_steps']}")
    print(f"      STEP {st['step_number']}: {st['current_step']['instruction']}")

    st = pg.step_session(thread_id, worked=False)
    print(f"  operator reports worked=FALSE  ->  branch to the engineer's fallback")
    print(f"      now step {st['step_number']}/{st['total_steps']} "
          f"(on_alternate_path={st['on_alternate_path']})")
    print(f"      STEP {st['step_number']}: {st['current_step']['instruction']}")

    st = pg.step_session(thread_id, worked=False)
    print(f"  operator reports worked=FALSE again  ->  advance to next fallback")
    print(f"      now step {st['step_number']}/{st['total_steps']} "
          f"(on_alternate_path={st['on_alternate_path']})")
    print(f"      STEP {st['step_number']}: {st['current_step']['instruction']}")

    # -- BEAT 3 : survive a process kill ------------------------------------- #
    beat(3, "SURVIVE A PROCESS KILL  (state lives in Atlas, not memory)")
    print("  simulating a hard kill: discarding ALL in-memory graph state...")
    pg._graph = None                       # drop compiled graph + checkpointer handle
    resumed = pg.get_session(thread_id)    # rehydrated purely from the Atlas checkpoint
    print(f"  reloaded session {thread_id} from Atlas:")
    print(f"      status={resumed['status']}  resumed at step "
          f"{resumed['step_number']}/{resumed['total_steps']}")
    print(f"      STEP {resumed['step_number']}: {resumed['current_step']['instruction']}")
    print(f"      history so far: {[h['worked'] for h in resumed['history']]}")

    # -- BEAT 4 : ablation wipe ---------------------------------------------- #
    beat(4, "REMOVE MEI'S KNOWLEDGE  (ablation wipe)")
    docs = list(db.procedures.find({}))
    t0 = time.perf_counter()
    db.procedures_backup.delete_many({})
    db.procedures_backup.insert_many(docs)
    db.procedures.delete_many({})
    print(f"  dumped {len(docs)} procedures to procedures_backup and cleared them "
          f"in {time.perf_counter()-t0:.2f}s")
    gaps_before = db.knowledge_gaps.count_documents({})
    for _ in range(20):
        res = retrieve_query(db)
        if res["gap_created"]:
            break
        time.sleep(0.5)
    print(f"  same question, no captured knowledge:")
    if res["gap_created"]:
        print(f"      HONEST FAILURE: gap_created=True  gap_id={res['gap_id']}")
        print(f"      nearest guess: {(res['fault_class_guess'] or {}).get('fault_name')} "
              f"(confidence {(res['fault_class_guess'] or {}).get('confidence')})")
        print(f"      knowledge_gaps written: {gaps_before} -> "
              f"{db.knowledge_gaps.count_documents({})}  (origin=operator_query)")
    else:
        print("      (unexpected: retrieval still returned a hit)")

    # -- BEAT 5 : restore ---------------------------------------------------- #
    beat(5, "RESTORE  (bring Mei back)")
    back = list(db.procedures_backup.find({}))
    t0 = time.perf_counter()
    db.procedures.delete_many({})
    db.procedures.insert_many(back)
    db.procedures_backup.delete_many({})
    print(f"  restored {len(back)} procedures in {time.perf_counter()-t0:.2f}s")
    # Wait for the vector index to fully catch up: recovery means the SAME fault
    # we found pre-wipe returns, not just any hit that indexed first.
    for _ in range(30):
        res = retrieve_query(db)
        if res["matches"] and not res["gap_created"] \
                and res["matches"][0]["fault_code"] == expected_code:
            break
        time.sleep(0.5)
    top = res["matches"][0]
    print(f"  same question again:")
    print(f"      RECOVERED: {top['fault_code']} {top['fault_name']} "
          f"by {top['engineer']} (confidence {top['confidence']})")

    # demo hygiene: beat 4's query wrote a gap (for a fault we actually have).
    # Remove it so rehearsals don't accumulate junk in the operator_query queue.
    db.knowledge_gaps.delete_many({"query_text": QUERY})

    print(f"\n{LINE}\nDEMO COMPLETE -- retrieval, guided execution, kill-resume, "
          f"and ablation all ran on live Atlas.\n{LINE}\n")


if __name__ == "__main__":
    main()
