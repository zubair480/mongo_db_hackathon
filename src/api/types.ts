/**
 * Successor API contract.
 *
 * Mocked in-browser while VITE_API_BASE is empty.
 *
 * Endpoints
 *   GET  /memory
 *   POST /query            { query }
 *   POST /step/next        { procedureId, currentIndex }
 *   POST /feedback         { procedureId, stepIndex, worked }
 *   POST /memory/wipe
 *   POST /memory/restore
 *   WS   /stream
 */

export type VoiceState = "listening" | "thinking" | "speaking" | "paused";
export type Speaker = "INT" | "ENG";
export type MemoryState = "live" | "wiped";
export type AppView = "interview" | "help";
export type TopicStatus = "done" | "current" | "upcoming";

export type InterviewTopic = {
  id: string;
  name: string;
  status: TopicStatus;
};

export type ProcedureStep = {
  id: string;
  text: string;
};

export type TranscriptLine = {
  id: string;
  speaker: Speaker;
  text: string;
};

export type ClarifyItem = {
  id: string;
  question: string;
};

export type Procedure = {
  id: string;
  name: string;
  captured: boolean;
  successRate: number;
  trials: number;
  steps: string[];
};

export type MemoryPayload = {
  state: MemoryState;
  documents: number;
};

export type Step = {
  index: number;
  total: number;
  instruction: string;
};

export type Attribution = {
  engineer: string;
  capturedAt: string;
};

export type MatchInspector = {
  keywordHit: string | null;
  vectorScore: number | null;
  rerankScore: number | null;
  candidates: number;
  documents: number;
};

export type QueryResponse = {
  ok: boolean;
  reason?: "memory_wiped" | "no_match";
  procedureId?: string;
  procedureTitle?: string;
  step?: Step;
  attribution?: Attribution;
  match: MatchInspector;
};

export type FeedbackResponse = {
  ok: boolean;
  successRate: number;
  trials: number;
};

export type KnowledgeStats = {
  captured: number;
  total: number;
  stillToReview: number;
  capturedNames: string[];
};

export type InterviewSnapshot = {
  voice: VoiceState;
  question: string;
  topicTitle: string;
  transcript: TranscriptLine[];
  steps: ProcedureStep[];
  clarify: ClarifyItem[];
  ready: boolean;
  confirmed: boolean;
  complete: boolean;
  paused: boolean;
  started: boolean;
  topics: InterviewTopic[];
  stats: KnowledgeStats;
};

export type StreamEvent =
  | ({ type: "hydrate" } & InterviewSnapshot)
  | { type: "voice"; state: VoiceState }
  | { type: "transcript"; line: TranscriptLine }
  | { type: "question"; text: string }
  | { type: "steps"; steps: ProcedureStep[] }
  | { type: "clarify"; items: ClarifyItem[] }
  | { type: "procedure_ready" }
  | { type: "procedure_confirmed"; stats: KnowledgeStats; topics: InterviewTopic[] }
  | { type: "interview_started" }
  | { type: "interview_ended"; stats: KnowledgeStats }
  | { type: "paused"; paused: boolean }
  | { type: "memory"; state: MemoryState; documents: number }
  | { type: "snapshot"; memory: MemoryPayload; stats: KnowledgeStats };
