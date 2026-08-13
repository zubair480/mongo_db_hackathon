import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api } from "./api/client";
import { THIS_AGENT } from "./api/fixtures";
import type {
  CoveragePayload,
  GapItem,
  MemoryPayload,
  QueryResponse,
  StationIdentity,
  TranscriptLine,
} from "./api/types";

type Store = {
  coverage: CoveragePayload;
  gaps: GapItem[];
  transcript: TranscriptLine[];
  memory: MemoryPayload;
  station: StationIdentity;
  justCapturedId: string | null;
  queryResult: QueryResponse | null;
  lastQuery: string;
  busy: boolean;
  wipe: () => Promise<void>;
  restore: () => Promise<void>;
  runQuery: (q: string) => Promise<void>;
  markStep: (worked: boolean) => Promise<void>;
};

const Ctx = createContext<Store | null>(null);

const EMPTY_COVERAGE: CoveragePayload = { captured: 0, total: 60, stations: [] };
const EMPTY_MEMORY: MemoryPayload = { state: "live", collection: "procedures", documents: 0 };

export function SuccessorProvider({ children }: { children: ReactNode }) {
  const [coverage, setCoverage] = useState<CoveragePayload>(EMPTY_COVERAGE);
  const [gaps, setGaps] = useState<GapItem[]>([]);
  const [transcript, setTranscript] = useState<TranscriptLine[]>([]);
  const [memory, setMemory] = useState<MemoryPayload>(EMPTY_MEMORY);
  const [station, setStation] = useState<StationIdentity>(THIS_AGENT);
  const [justCapturedId, setJustCapturedId] = useState<string | null>(null);
  const [queryResult, setQueryResult] = useState<QueryResponse | null>(null);
  const [lastQuery, setLastQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const bloomTimer = useRef<number | null>(null);

  const refreshGaps = useCallback(async () => {
    setGaps(await api.getGaps());
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const [c, g, t, m, s] = await Promise.all([
        api.getCoverage(),
        api.getGaps(),
        api.getTranscript(),
        api.getMemory(),
        api.getStation(),
      ]);
      if (cancelled) return;
      setCoverage(c);
      setGaps(g);
      setTranscript(t);
      setMemory(m);
      setStation(s);
    })();

    const unsub = api.connectStream((event) => {
      if (event.type === "transcript") {
        setTranscript((prev) => [...prev, { t: event.t, speaker: event.speaker, text: event.text }]);
        return;
      }
      if (event.type === "procedure_captured") {
        setJustCapturedId(event.procedureId);
        if (bloomTimer.current) window.clearTimeout(bloomTimer.current);
        bloomTimer.current = window.setTimeout(() => setJustCapturedId(null), 2200);
        setCoverage((prev) => ({
          ...prev,
          captured: event.captured,
          total: event.total,
          stations: prev.stations.map((st) => ({
            ...st,
            procedures: st.procedures.map((p) =>
              p.id === event.procedureId ? { ...p, captured: true } : p,
            ),
          })),
        }));
        setGaps((prev) => prev.filter((g) => g.id !== event.procedureId));
        setMemory((prev) => ({ ...prev, documents: event.captured, state: "live" }));
        return;
      }
      if (event.type === "snapshot") {
        setCoverage(event.coverage);
        setMemory(event.memory);
        void refreshGaps();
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
      if (event.type === "memory") {
        setMemory((prev) => ({
          ...prev,
          state: event.state,
          documents: event.documents,
        }));
      }
    });

    return () => {
      cancelled = true;
      unsub();
      if (bloomTimer.current) window.clearTimeout(bloomTimer.current);
    };
  }, [refreshGaps]);

  const wipe = useCallback(async () => {
    const next = await api.wipe();
    setCoverage(next);
    setMemory(await api.getMemory());
    setGaps(await api.getGaps());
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
    setCoverage(next);
    setMemory(await api.getMemory());
    setGaps(await api.getGaps());
    setQueryResult(null);
  }, []);

  const runQuery = useCallback(
    async (q: string) => {
      setBusy(true);
      setLastQuery(q);
      try {
        const res = await api.query(q, station.stationId);
        setQueryResult(res);
      } finally {
        setBusy(false);
      }
    },
    [station.stationId],
  );

  const markStep = useCallback(
    async (worked: boolean) => {
      const current = queryResult;
      if (!current?.procedureId || !current.step) return;
      setBusy(true);
      try {
        const fb = await api.feedback(current.procedureId, current.step.index, worked);
        const next = await api.nextStep(current.procedureId, current.step.index);
        if (next.attribution) {
          next.attribution = {
            ...next.attribution,
            successRate: fb.successRate,
            trials: fb.trials,
          };
        }
        setQueryResult(next);
      } finally {
        setBusy(false);
      }
    },
    [queryResult],
  );

  const value = useMemo<Store>(
    () => ({
      coverage,
      gaps,
      transcript,
      memory,
      station,
      justCapturedId,
      queryResult,
      lastQuery,
      busy,
      wipe,
      restore,
      runQuery,
      markStep,
    }),
    [
      coverage,
      gaps,
      transcript,
      memory,
      station,
      justCapturedId,
      queryResult,
      lastQuery,
      busy,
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
