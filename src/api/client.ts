import { mockStore } from "./mockStore";
import type {
  FeedbackResponse,
  MemoryPayload,
  QueryResponse,
  StreamEvent,
} from "./types";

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

export const api = {
  useMock: USE_MOCK,

  async getMemory(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.memoryPayload();
    return http("/memory");
  },

  async query(query: string): Promise<QueryResponse> {
    if (USE_MOCK) return mockStore.query(query);
    return http("/query", {
      method: "POST",
      body: JSON.stringify({ query }),
    });
  },

  async nextStep(procedureId: string, currentIndex: number): Promise<QueryResponse> {
    if (USE_MOCK) return mockStore.nextStep(procedureId, currentIndex);
    return http("/step/next", {
      method: "POST",
      body: JSON.stringify({ procedureId, currentIndex }),
    });
  },

  async feedback(procedureId: string, stepIndex: number, worked: boolean): Promise<FeedbackResponse> {
    if (USE_MOCK) return mockStore.feedback(procedureId, worked);
    return http("/feedback", {
      method: "POST",
      body: JSON.stringify({ procedureId, stepIndex, worked }),
    });
  },

  async wipe(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.wipe();
    return http("/memory/wipe", { method: "POST" });
  },

  async restore(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.restore();
    return http("/memory/restore", { method: "POST" });
  },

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
    const ws = new WebSocket(WS_URL);
    ws.addEventListener("message", (msg) => {
      try {
        onEvent(JSON.parse(String(msg.data)) as StreamEvent);
      } catch {
        /* ignore malformed frames */
      }
    });
    return () => ws.close();
  },
};
