import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api } from "./api/client";
import {
  CURRENT_TOPIC_TITLE,
  INITIAL_CAPTURED,
  INTERVIEW_TOPICS,
  STILL_TO_REVIEW,
  TOTAL_PROCEDURES,
} from "./api/fixtures";
import type {
  AppView,
  ClarifyItem,
  InterviewTopic,
  KnowledgeStats,
  MemoryPayload,
  ProcedureStep,
  QueryResponse,
  TranscriptLine,
  VoiceState,
} from "./api/types";

type Store = {
  view: AppView;
  setView: (view: AppView) => void;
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
  memory: MemoryPayload;
  queryResult: QueryResponse | null;
  lastQuery: string;
  busy: boolean;
  editingSteps: boolean;
  editingTranscriptId: string | null;
  recordingMs: number;
  startInterview: () => void;
  pauseInterview: () => void;
  resumeInterview: () => void;
  endInterview: () => void;
  replayInterview: () => void;
  confirmProcedure: () => void;
  startEditingSteps: () => void;
  updateStep: (id: string, text: string) => void;
  startEditingTranscript: (id: string) => void;
  saveTranscript: (id: string, text: string) => void;
  cancelEditTranscript: () => void;
  wipe: () => Promise<void>;
  restore: () => Promise<void>;
  runQuery: (q: string) => Promise<void>;
  markStep: (worked: boolean) => Promise<void>;
};

const Ctx = createContext<Store | null>(null);

const EMPTY_STATS: KnowledgeStats = {
  captured: INITIAL_CAPTURED,
  total: TOTAL_PROCEDURES,
  stillToReview: STILL_TO_REVIEW,
  capturedNames: [],
};

export function SuccessorProvider({ children }: { children: ReactNode }) {
  const [view, setView] = useState<AppView>("interview");
  const [voice, setVoice] = useState<VoiceState>("paused");
  const [question, setQuestion] = useState("");
  const [topicTitle, setTopicTitle] = useState(CURRENT_TOPIC_TITLE);
  const [transcript, setTranscript] = useState<TranscriptLine[]>([]);
  const [steps, setSteps] = useState<ProcedureStep[]>([]);
  const [clarify, setClarify] = useState<ClarifyItem[]>([]);
  const [ready, setReady] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [complete, setComplete] = useState(false);
  const [paused, setPaused] = useState(false);
  const [started, setStarted] = useState(false);
  const [topics, setTopics] = useState<InterviewTopic[]>(INTERVIEW_TOPICS);
  const [stats, setStats] = useState<KnowledgeStats>(EMPTY_STATS);
  const [memory, setMemory] = useState<MemoryPayload>({ state: "live", documents: INITIAL_CAPTURED });
  const [queryResult, setQueryResult] = useState<QueryResponse | null>(null);
  const [lastQuery, setLastQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [editingSteps, setEditingSteps] = useState(false);
  const [editingTranscriptId, setEditingTranscriptId] = useState<string | null>(null);
  const [recordingMs, setRecordingMs] = useState(0);

  useEffect(() => {
    const unsub = api.connectStream((event) => {
      switch (event.type) {
        case "hydrate":
          setVoice(event.voice);
          setQuestion(event.question);
          setTopicTitle(event.topicTitle);
          setTranscript(event.transcript);
          setSteps(event.steps);
          setClarify(event.clarify);
          setReady(event.ready);
          setConfirmed(event.confirmed);
          setComplete(event.complete);
          setPaused(event.paused);
          setStarted(event.started);
          setTopics(event.topics);
          setStats(event.stats);
          setMemory((prev) => ({ ...prev, documents: event.stats.captured }));
          return;
        case "voice":
          setVoice(event.state);
          return;
        case "transcript":
          setTranscript((prev) => [...prev, event.line]);
          return;
        case "question":
          setQuestion(event.text);
          return;
        case "steps":
          setSteps(event.steps);
          return;
        case "clarify":
          setClarify(event.items);
          return;
        case "procedure_ready":
          setReady(true);
          return;
        case "procedure_confirmed":
          setConfirmed(true);
          setReady(true);
          setEditingSteps(false);
          setStats(event.stats);
          setTopics(event.topics);
          setMemory((prev) => ({ ...prev, documents: event.stats.captured, state: "live" }));
          return;
        case "interview_started":
          setStarted(true);
          setPaused(false);
          setComplete(false);
          return;
        case "interview_ended":
          setComplete(true);
          setPaused(false);
          setVoice("paused");
          setStats(event.stats);
          if (event.stats.capturedNames.includes("Troubleshooting a stuck order")) {
            setConfirmed(true);
          }
          return;
        case "paused":
          setPaused(event.paused);
          return;
        case "memory":
          setMemory({ state: event.state, documents: event.documents });
          return;
        case "snapshot":
          setMemory(event.memory);
          setStats(event.stats);
          if (event.memory.state === "wiped") {
            setQueryResult((prev) =>
              prev
                ? {
                    ok: false,
                    reason: "memory_wiped",
                    match: {
                      ...prev.match,
                      documents: 0,
                      keywordHit: null,
                      vectorScore: null,
                      rerankScore: null,
                      candidates: 0,
                    },
                  }
                : null,
            );
          } else {
            setQueryResult(null);
          }
          return;
      }
    });
    return unsub;
  }, []);

  useEffect(() => {
    if (!started || paused || complete) return;
    const startedAt = Date.now() - recordingMs;
    const id = window.setInterval(() => setRecordingMs(Date.now() - startedAt), 250);
    return () => window.clearInterval(id);
    // Preserve elapsed across pause/resume; do not restart from recordingMs each tick.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [started, paused, complete]);

  const startInterview = useCallback(() => {
    // Later: open mic / start ElevenLabs session here, then notify backend.
    setRecordingMs(0);
    api.startInterview();
  }, []);
  const pauseInterview = useCallback(() => api.pauseInterview(), []);
  const resumeInterview = useCallback(() => api.resumeInterview(), []);
  const endInterview = useCallback(() => api.endInterview(), []);
  const replayInterview = useCallback(() => {
    setRecordingMs(0);
    setQueryResult(null);
    setEditingSteps(false);
    setEditingTranscriptId(null);
    setView("interview");
    api.replayInterview();
  }, []);

  const confirmProcedure = useCallback(() => {
    api.confirmProcedure();
  }, []);

  const startEditingSteps = useCallback(() => setEditingSteps(true), []);

  const updateStep = useCallback((id: string, text: string) => {
    setSteps((prev) => prev.map((s) => (s.id === id ? { ...s, text } : s)));
    api.editStep(id, text);
  }, []);

  const startEditingTranscript = useCallback((id: string) => {
    setEditingTranscriptId(id);
  }, []);

  const saveTranscript = useCallback((id: string, text: string) => {
    setTranscript((prev) => prev.map((l) => (l.id === id ? { ...l, text } : l)));
    api.editTranscript(id, text);
    setEditingTranscriptId(null);
  }, []);

  const cancelEditTranscript = useCallback(() => setEditingTranscriptId(null), []);

  const wipe = useCallback(async () => {
    const next = await api.wipe();
    setMemory(next);
    setStats((prev) => ({ ...prev, captured: 0, stillToReview: TOTAL_PROCEDURES }));
    setQueryResult((prev) =>
      prev
        ? {
            ok: false,
            reason: "memory_wiped",
            match: {
              ...prev.match,
              documents: 0,
              keywordHit: null,
              vectorScore: null,
              rerankScore: null,
              candidates: 0,
            },
          }
        : null,
    );
  }, []);

  const restore = useCallback(async () => {
    const next = await api.restore();
    setMemory(next);
    setQueryResult(null);
  }, []);

  const runQuery = useCallback(async (q: string) => {
    setBusy(true);
    setLastQuery(q);
    try {
      setQueryResult(await api.query(q));
    } finally {
      setBusy(false);
    }
  }, []);

  const markStep = useCallback(
    async (worked: boolean) => {
      const current = queryResult;
      if (!current?.procedureId || !current.step) return;
      setBusy(true);
      try {
        await api.feedback(current.procedureId, current.step.index, worked);
        setQueryResult(await api.nextStep(current.procedureId, current.step.index));
      } finally {
        setBusy(false);
      }
    },
    [queryResult],
  );

  const value = useMemo<Store>(
    () => ({
      view,
      setView,
      voice,
      question,
      topicTitle,
      transcript,
      steps,
      clarify,
      ready,
      confirmed,
      complete,
      paused,
      started,
      topics,
      stats,
      memory,
      queryResult,
      lastQuery,
      busy,
      editingSteps,
      editingTranscriptId,
      recordingMs,
      startInterview,
      pauseInterview,
      resumeInterview,
      endInterview,
      replayInterview,
      confirmProcedure,
      startEditingSteps,
      updateStep,
      startEditingTranscript,
      saveTranscript,
      cancelEditTranscript,
      wipe,
      restore,
      runQuery,
      markStep,
    }),
    [
      view,
      voice,
      question,
      topicTitle,
      transcript,
      steps,
      clarify,
      ready,
      confirmed,
      complete,
      paused,
      started,
      topics,
      stats,
      memory,
      queryResult,
      lastQuery,
      busy,
      editingSteps,
      editingTranscriptId,
      recordingMs,
      startInterview,
      pauseInterview,
      resumeInterview,
      endInterview,
      replayInterview,
      confirmProcedure,
      startEditingSteps,
      updateStep,
      startEditingTranscript,
      saveTranscript,
      cancelEditTranscript,
      wipe,
      restore,
      runQuery,
      markStep,
    ],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useSuccessor(): Store {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useSuccessor outside provider");
  return ctx;
}
