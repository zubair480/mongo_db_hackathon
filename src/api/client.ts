import { mockStore } from "./mockStore";
import { THIS_AGENT } from "./fixtures";
import type {
  CoveragePayload,
  FeedbackResponse,
  GapItem,
  MemoryPayload,
  QueryResponse,
  StationIdentity,
  StreamEvent,
  TranscriptLine,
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

  async getCoverage(): Promise<CoveragePayload> {
    if (USE_MOCK) return mockStore.coverage();
    return http("/coverage");
  },

  async getGaps(): Promise<GapItem[]> {
    if (USE_MOCK) return mockStore.gaps();
    return http("/gaps");
  },

  async getTranscript(): Promise<TranscriptLine[]> {
    if (USE_MOCK) return [...mockStore.transcript];
    return http("/transcript");
  },

  async getStation(): Promise<StationIdentity> {
    if (USE_MOCK) return THIS_AGENT;
    return http("/station");
  },

  async getMemory(): Promise<MemoryPayload> {
    if (USE_MOCK) return mockStore.memoryPayload();
    return http("/memory");
  },

  async query(query: string, stationId: string): Promise<QueryResponse> {
    if (USE_MOCK) return mockStore.query(query, stationId);
    return http("/query", {
      method: "POST",
      body: JSON.stringify({ query, stationId }),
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

  async wipe(): Promise<CoveragePayload> {
    if (USE_MOCK) return mockStore.wipe();
    return http("/memory/wipe", { method: "POST" });
  },

  async restore(): Promise<CoveragePayload> {
    if (USE_MOCK) return mockStore.restore();
    return http("/memory/restore", { method: "POST" });
  },

  connectStream(onEvent: (event: StreamEvent) => void): () => void {
    if (USE_MOCK) {
      const unsub = mockStore.subscribe(onEvent);
      mockStore.startInterview();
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
