# mongo_db_hackathon — "Successor"

Capture a departing SMT process engineer's troubleshooting knowledge, then deploy
it to workstation agents so operators can resolve faults without him.

This repo is the **retrieval + execution core** (owns MongoDB, hybrid search,
and the step-by-step procedure graph). UI and the interview agent are owned by
teammates.

## Layout

| Path                       | What                                                        |
| -------------------------- | ---------------------------------------------------------- |
| `contract.py`              | API contract (Pydantic models) — the team codes to this    |
| `db/schema.py`             | Atlas collections + Vector Search + Search indexes         |
| `seed.py`                  | 6 stations, 60 fault classes, 22 captured procedures       |
| `retrieval/hybrid.py`      | Atlas Search + Vector fused with rank fusion → gap detect  |
| `graph/procedure_graph.py` | LangGraph one-step-at-a-time executor, Mongo checkpointer  |
| `app.py`                   | FastAPI exposing all of the above                          |

## Run (cmd.exe)

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt

    REM put MONGODB_URI and FIREWORKS_API_KEY in .env (see .env.example)

    python -m db.schema      REM indexes FIRST (they take time to build)
    python seed.py           REM taxonomy + procedures + fix history
    uvicorn app:app --reload REM API on http://127.0.0.1:8000

Embeddings use Fireworks (nomic-embed-text-v1.5, OpenAI-compatible) via
FIREWORKS_API_KEY. No key? They fall back to a deterministic offline vector so the
demo still runs with just an Atlas URI (semantic quality is reduced).

## API (canonical — see `contract.py` or GET /contract)

| Endpoint | Purpose |
| -------- | ------- |
| `POST /retrieve` | Hybrid keyword+vector retrieval → procedure or `gap_created` |
| `POST /session/start` · `POST /session/step` · `GET /session/{id}` | One-step-at-a-time execution, resume-safe |
| `GET /coverage` | captured/total + by_station + gaps (operator_query first) |
| `GET /stations` · `GET /health` | basics |
| `POST /interview/next_question` · `POST /interview/answer` | STUBS (Roshni owns the agent) |
| `POST /procedures` | Validator writeback (async); marks fault captured, resolves gaps |
| `WS /stream` | events: `procedure_captured`, `coverage_changed`, `gap_created`, `fix_confirmed` |
| `POST /demo/wipe` · `POST /demo/restore` | Ablation demo — remove/restore Mei's knowledge (<0.5s each) |

**Gap loop:** a `/retrieve` below the confidence threshold writes a `knowledge_gap`
with `origin="operator_query"` + the query text, emits `gap_created`, and surfaces
first in `/coverage` — so the interview agent can say "someone asked this and I
couldn't answer."
