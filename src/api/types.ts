/**
 * Successor API contract.
 *
 * Mocked in-browser while VITE_API_BASE is empty.
 * Swap at ~1:55 by setting:
 *   VITE_API_BASE=http://<backend>
 *   VITE_WS_URL=ws://<backend>/stream
 *
 * Endpoints
 *   GET  /coverage
 *   GET  /gaps
 *   GET  /transcript
 *   GET  /station
 *   GET  /memory
 *   POST /query            { query, stationId }
 *   POST /step/next        { procedureId, currentIndex }
 *   POST /feedback         { procedureId, stepIndex, worked }
 *   POST /memory/wipe
 *   POST /memory/restore
 *   WS   /stream
 */

export type Priority = 1 | 2 | 3 | 4;
export type Speaker = "INT" | "ENG" | "SYS";
export type MemoryState = "live" | "wiped";

export type Procedure = {
  id: string;
  code: string;
  name: string;
  captured: boolean;
  priority: Priority;
  successRate: number;
  trials: number;
};

export type Station = {
  id: string;
  name: string;
  short: string;
  procedures: Procedure[];
};

export type CoveragePayload = {
  captured: number;
  total: number;
  stations: Station[];
};

export type GapItem = {
  id: string;
  code: string;
  name: string;
  stationId: string;
  stationName: string;
  priority: Priority;
};

export type TranscriptLine = {
  t: string;
  speaker: Speaker;
  text: string;
};

export type StationIdentity = {
  stationId: string;
  name: string;
  boardRev: string;
  line: string;
  assetTag: string;
};

export type MemoryPayload = {
  state: MemoryState;
  collection: "procedures";
  documents: number;
};

export type Step = {
  index: number;
  total: number;
  instruction: string;
};

export type Attribution = {
  engineer: string;
  engineerId: string;
  capturedAt: string;
  successRate: number;
  trials: number;
  station: string;
};

export type MatchInspector = {
  collection: "procedures";
  keywordHit: string | null;
  keywordIndex: string;
  vectorScore: number | null;
  vectorIndex: string;
  rerankScore: number | null;
  fusion: string;
  candidates: number;
  documents: number;
};

export type QueryResponse = {
  ok: boolean;
  reason?: "memory_wiped" | "no_match";
  procedureId?: string;
  procedureTitle?: string;
  procedureCode?: string;
  step?: Step;
  attribution?: Attribution;
  match: MatchInspector;
};

export type FeedbackResponse = {
  ok: boolean;
  successRate: number;
  trials: number;
};

export type StreamEvent =
  | { type: "transcript"; t: string; speaker: Speaker; text: string }
  | {
      type: "procedure_captured";
      procedureId: string;
      captured: number;
      total: number;
    }
  | { type: "coverage"; captured: number; total: number }
  | { type: "memory"; state: MemoryState; documents: number }
  | { type: "snapshot"; coverage: CoveragePayload; memory: MemoryPayload };
