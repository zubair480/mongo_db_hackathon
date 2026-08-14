import { mockStore } from "./mockStore";
import type {
  FeedbackResponse,
  MemoryPayload,
  QueryResponse,
  StreamEvent,
} from "./types";

/**
 * Real backend is zubair480/mongo_db_hackathon (app.py).
 * The UI was written against endpoints that do not exist on it; every REST call
 * is translated here. Only WS /stream matched already.
 *
 *   UI                   ->  backend
 *   GET  /memory         ->  GET  /coverage + /health
 *   POST /query          ->  POST /retrieve      {query_text}  (not {query})
 *   POST /step/next      ->  POST /session/step  (needs a thread_id, minted by
 *                            POST /session/start — the UI has no concept of
 *                            one, so it is held in module state below)
 *   POST /feedback       ->  POST /session/step  {worked}
 *   POST /memory/wipe    ->  POST /demo/wipe
 *   POST /memory/restore ->  POST /demo/restore
 */

const BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");
export const USE_MOCK = BASE.length === 0;
const WS_URL = import.meta.env.VITE_WS_URL || (BASE ? BASE.replace(/^http/, "ws") + "/stream" : "");

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    throw new Error(`${init?.method ?? "GET"} ${path} → ${res.status}`);
  }
  return res.json() as Promise<T>;
}

// --- session state the UI does not model but /session/* requires -------------
let threadId: string | null = null;
let liveProcedureId: string | null = null;
let totalSteps = 0;

function emptyMatch(documents = 0) {
  return { keywordHit: null, vectorScore: null, rerankScore: null, candidates: 0, documents };
}

async function documentCount(): Promise<number> {
  try {
    const h: any = await http("/health");
    return h?.collections?.procedures ?? 0;
  } catch {
    return 0;
  }
}

/** backend /retrieve hit|gap  ->  UI QueryResponse */
function toQueryResponse(r: any, documents: number): QueryResponse {
  if (r.gap_created) {
    return { ok: false, reason: "no_match", match: emptyMatch(documents) };
  }
  const steps: any[] = r.steps ?? [];
  totalSteps = steps.length;
  liveProcedureId = r.procedure_id;
  const d = r.match_debug ?? {};
  return {
    ok: true,
    procedureId: r.procedure_id,
    procedureTitle: r.fault_name,
    step: steps.length
      ? { index: 1, total: steps.length, instruction: steps[0].instruction ?? "" }
      : undefined,
    attribution: { engineer: r.source_engineer ?? "", capturedAt: r.station_name ?? "" },
    match: {
      keywordHit: d.keyword_hits ? String(d.keyword_hits) : null,
      vectorScore: d.vector_score ?? null,
      rerankScore: d.rerank_score ?? null,
      candidates: (r.alternatives?.length ?? 0) + 1,
      documents,
    },
  };
}

export const api = {
  useMock: USE_MOCK,

  async getMemory(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.memoryPayload();
    const documents = await documentCount();
    return { state: documents > 0 ? "live" : "wiped", documents };
  },

  async query(query: string): Promise<QueryResponse> {
    if (USE_MOCK) return mockStore.query(query);
    const documents = await documentCount();
    if (documents === 0) {
      return { ok: false, reason: "memory_wiped", match: emptyMatch(0) };
    }
    const r: any = await http("/retrieve", {
      method: "POST",
      body: JSON.stringify({ query_text: query, top_k: 5 }),
    });
    const mapped = toQueryResponse(r, documents);
    // mint a session so step-through works from the first answer
    if (mapped.ok && liveProcedureId) {
      try {
        const s: any = await http("/session/start", {
          method: "POST",
          body: JSON.stringify({ procedure_id: liveProcedureId }),
        });
        threadId = s.thread_id;
        if (s.first_step?.instruction && mapped.step) {
          mapped.step.instruction = s.first_step.instruction;
        }
      } catch {
        threadId = null;
      }
    }
    return mapped;
  },

  async nextStep(procedureId: string, currentIndex: number): Promise<QueryResponse> {
    if (USE_MOCK) return mockStore.nextStep(procedureId, currentIndex);
    const documents = await documentCount();
    if (!threadId) return { ok: false, reason: "no_match", match: emptyMatch(documents) };
    const s: any = await http("/session/step", {
      method: "POST",
      body: JSON.stringify({ thread_id: threadId, worked: false, step_index: currentIndex }),
    });
    return {
      ok: !s.done,
      procedureId,
      step: s.next_step
        ? {
            index: s.step_number ?? currentIndex + 1,
            total: s.total_steps ?? totalSteps,
            instruction: s.next_step.instruction ?? "",
          }
        : undefined,
      match: emptyMatch(documents),
    };
  },

  async feedback(procedureId: string, stepIndex: number, worked: boolean): Promise<FeedbackResponse> {
    if (USE_MOCK) return mockStore.feedback(procedureId, worked);
    if (!threadId) return { ok: false, successRate: 0, trials: 0 };
    await http("/session/step", {
      method: "POST",
      body: JSON.stringify({ thread_id: threadId, worked, step_index: stepIndex }),
    });
    // backend returns no running rate on this route; surface confirmation only
    return { ok: true, successRate: 0, trials: 0 };
  },

  async wipe(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.wipe();
    await http("/demo/wipe", { method: "POST" });
    return { state: "wiped", documents: 0 };
  },

  async restore(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.restore();
    const r: any = await http("/demo/restore", { method: "POST" });
    return { state: "live", documents: r.restored ?? (await documentCount()) };
  },

  /**
   * Real speech-to-text. Posts a recorded slice to the backend, which runs it
   * through ElevenLabs Scribe and returns text for the live transcript.
   * Requires a live backend — there is no mock STT.
   */
  async transcribe(blob: Blob, speaker: "INT" | "ENG" = "ENG"): Promise<string> {
    if (USE_MOCK) throw new Error("transcription needs a live backend (VITE_API_BASE)");
    const ext = blob.type.includes("ogg") ? "ogg" : blob.type.includes("mp4") ? "m4a" : "webm";
    const fd = new FormData();
    fd.append("file", blob, `slice.${ext}`);
    fd.append("speaker", speaker);
    const res = await fetch(`${BASE}/interview/transcribe`, { method: "POST", body: fd });
    if (!res.ok) throw new Error(`transcribe → ${res.status} ${await res.text()}`);
    const j = await res.json();
    return (j.text ?? "").trim();
  },

  // --- interview mode -------------------------------------------------------
  // The backend's /interview/* are functional stubs and the UI drives these as
  // local state, so they stay on mockStore even when live. Wiring them for real
  // means routing through successor_voice/interview_handlers.py.
  pauseInterview() {
    mockStore.pauseInterview();
  },

  resumeInterview() {
    mockStore.resumeInterview();
  },

  startInterview() {
    mockStore.startInterview();
  },

  endInterview() {
    mockStore.endInterview();
  },

  replayInterview() {
    mockStore.replayInterview();
  },

  confirmProcedure() {
    mockStore.confirmProcedure();
  },

  editTranscript(id: string, text: string) {
    mockStore.editTranscript(id, text);
  },

  editStep(id: string, text: string) {
    mockStore.editStep(id, text);
  },

  connectStream(onEvent: (event: StreamEvent) => void): () => void {
    if (USE_MOCK) {
      const unsub = mockStore.subscribe(onEvent);
      onEvent({ type: "hydrate", ...mockStore.snapshot() });
      return unsub;
    }
    // Live mode still drives interview state through mockStore (the backend's
    // /interview/* are stubs), so we MUST keep that subscription or every
    // interview control — Start, Pause, End — fires into a store nothing is
    // listening to and the UI never moves. Backend events stream in alongside.
    const unsub = mockStore.subscribe(onEvent);
    onEvent({ type: "hydrate", ...mockStore.snapshot() });
    const ws = new WebSocket(WS_URL);
    ws.addEventListener("message", (msg) => {
      try {
        onEvent(JSON.parse(String(msg.data)) as StreamEvent);
      } catch {
        /* ignore malformed frames */
      }
    });
    return () => {
      unsub();
      ws.close();
    };
  },
};
