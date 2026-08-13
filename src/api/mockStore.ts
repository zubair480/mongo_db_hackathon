import {
  CAPTURE_TARGET_ID,
  ENGINEER,
  INTERVIEW_SCRIPT,
  PROCEDURE_STEPS,
  STATIONS,
  fallbackSteps,
} from "./fixtures";
import type {
  CoveragePayload,
  FeedbackResponse,
  GapItem,
  MatchInspector,
  MemoryPayload,
  MemoryState,
  Procedure,
  QueryResponse,
  Station,
  StreamEvent,
  TranscriptLine,
} from "./types";

type Handler = (event: StreamEvent) => void;

type Snapshot = {
  stations: Station[];
  transcript: TranscriptLine[];
};

function cloneStations(stations: Station[]): Station[] {
  return stations.map((s) => ({
    ...s,
    procedures: s.procedures.map((p) => ({ ...p })),
  }));
}

function clock(): string {
  const d = new Date();
  return d.toTimeString().slice(0, 8);
}

function flatten(stations: Station[]): Procedure[] {
  return stations.flatMap((s) => s.procedures);
}

function capturedCount(stations: Station[]): number {
  return flatten(stations).filter((p) => p.captured).length;
}

function emptyMatch(documents: number): MatchInspector {
  return {
    collection: "procedures",
    keywordHit: null,
    keywordIndex: "proc_lexical",
    vectorScore: null,
    vectorIndex: "proc_vector",
    rerankScore: null,
    fusion: "$rankFusion",
    candidates: 0,
    documents,
  };
}

class MockStore {
  stations: Station[] = cloneStations(STATIONS);
  transcript: TranscriptLine[] = [];
  memory: MemoryState = "live";
  backup: Snapshot | null = null;
  handlers = new Set<Handler>();
  interviewStarted = false;
  timers: number[] = [];

  emit(event: StreamEvent) {
    this.handlers.forEach((h) => h(event));
  }

  subscribe(handler: Handler): () => void {
    this.handlers.add(handler);
    return () => this.handlers.delete(handler);
  }

  coverage(): CoveragePayload {
    const stations =
      this.memory === "wiped"
        ? this.stations.map((s) => ({
            ...s,
            procedures: s.procedures.map((p) => ({ ...p, captured: false })),
          }))
        : this.stations;
    const captured = this.memory === "wiped" ? 0 : capturedCount(this.stations);
    return {
      captured,
      total: flatten(this.stations).length,
      stations,
    };
  }

  gaps(): GapItem[] {
    if (this.memory === "wiped") return [];
    const items: GapItem[] = [];
    for (const station of this.stations) {
      for (const p of station.procedures) {
        if (!p.captured) {
          items.push({
            id: p.id,
            code: p.code,
            name: p.name,
            stationId: station.id,
            stationName: station.name,
            priority: p.priority,
          });
        }
      }
    }
    return items.sort((a, b) => a.priority - b.priority || a.code.localeCompare(b.code));
  }

  memoryPayload(): MemoryPayload {
    return {
      state: this.memory,
      collection: "procedures",
      documents: this.memory === "wiped" ? 0 : capturedCount(this.stations),
    };
  }

  findProcedure(id: string): { station: Station; procedure: Procedure } | null {
    for (const station of this.stations) {
      const procedure = station.procedures.find((p) => p.id === id);
      if (procedure) return { station, procedure };
    }
    return null;
  }

  capture(procedureId: string) {
    const found = this.findProcedure(procedureId);
    if (!found || found.procedure.captured) return;
    if (this.memory === "wiped" && this.backup) {
      for (const s of this.backup.stations) {
        const p = s.procedures.find((x) => x.id === procedureId);
        if (p) p.captured = true;
      }
      return;
    }
    found.procedure.captured = true;
    const captured = capturedCount(this.stations);
    const total = flatten(this.stations).length;
    this.emit({
      type: "procedure_captured",
      procedureId,
      captured,
      total,
    });
  }

  wipe() {
    if (this.memory === "wiped") return this.coverage();
    this.backup = {
      stations: cloneStations(this.stations),
      transcript: [...this.transcript],
    };
    this.memory = "wiped";
    const coverage = this.coverage();
    this.emit({ type: "memory", state: "wiped", documents: 0 });
    this.emit({ type: "snapshot", coverage, memory: this.memoryPayload() });
    return coverage;
  }

  restore() {
    if (this.memory !== "wiped" || !this.backup) return this.coverage();
    this.stations = cloneStations(this.backup.stations);
    this.memory = "live";
    this.backup = null;
    const coverage = this.coverage();
    this.emit({
      type: "memory",
      state: "live",
      documents: coverage.captured,
    });
    this.emit({ type: "snapshot", coverage, memory: this.memoryPayload() });
    return coverage;
  }

  query(query: string, stationId: string): QueryResponse {
    const docs = this.memoryPayload().documents;
    if (this.memory === "wiped") {
      return { ok: false, reason: "memory_wiped", match: emptyMatch(0) };
    }
    const q = query.trim().toLowerCase();
    if (!q) {
      return { ok: false, reason: "no_match", match: emptyMatch(docs) };
    }

    type Scored = {
      station: Station;
      procedure: Procedure;
      keywordHit: string | null;
      vector: number;
      rerank: number;
    };

    const captured = this.stations.flatMap((station) =>
      station.procedures
        .filter((p) => p.captured)
        .map((procedure) => {
          const hay = `${procedure.code} ${procedure.name} ${station.name}`.toLowerCase();
          const tokens = q.split(/\s+/).filter((t) => t.length > 2);
          const hits = tokens.filter((t) => hay.includes(t));
          const keywordHit = hits[0] ?? (hay.includes(q) ? q : null);
          const stationBoost = station.id === stationId ? 0.08 : 0;
          const nameOverlap = tokens.length ? hits.length / tokens.length : 0;
          const vector = Math.min(0.99, 0.42 + nameOverlap * 0.48 + stationBoost + (keywordHit ? 0.06 : 0));
          const rerank = Math.min(0.99, vector * 0.72 + (keywordHit ? 0.18 : 0) + stationBoost);
          return { station, procedure, keywordHit, vector, rerank };
        }),
    );

    captured.sort((a, b) => b.rerank - a.rerank);
    const best: Scored | undefined = captured[0];
    if (!best || best.rerank < 0.5) {
      return {
        ok: false,
        reason: "no_match",
        match: {
          ...emptyMatch(docs),
          candidates: Math.min(8, captured.length),
          documents: docs,
        },
      };
    }

    const steps = PROCEDURE_STEPS[best.procedure.id] ?? fallbackSteps(best.procedure.name, best.station.name);
    return {
      ok: true,
      procedureId: best.procedure.id,
      procedureTitle: best.procedure.name,
      procedureCode: best.procedure.code,
      step: { index: 1, total: steps.length, instruction: steps[0] },
      attribution: {
        engineer: ENGINEER.name,
        engineerId: ENGINEER.id,
        capturedAt: "2026-08-13",
        successRate: best.procedure.successRate,
        trials: best.procedure.trials,
        station: best.station.name,
      },
      match: {
        collection: "procedures",
        keywordHit: best.keywordHit,
        keywordIndex: "proc_lexical",
        vectorScore: Number(best.vector.toFixed(3)),
        vectorIndex: "proc_vector",
        rerankScore: Number(best.rerank.toFixed(3)),
        fusion: "$rankFusion",
        candidates: Math.min(8, captured.length),
        documents: docs,
      },
    };
  }

  nextStep(procedureId: string, currentIndex: number): QueryResponse {
    const docs = this.memoryPayload().documents;
    if (this.memory === "wiped") {
      return { ok: false, reason: "memory_wiped", match: emptyMatch(0) };
    }
    const found = this.findProcedure(procedureId);
    if (!found || !found.procedure.captured) {
      return { ok: false, reason: "no_match", match: emptyMatch(docs) };
    }
    const steps = PROCEDURE_STEPS[found.procedure.id] ?? fallbackSteps(found.procedure.name, found.station.name);
    const next = currentIndex + 1;
    const match: MatchInspector = {
      collection: "procedures",
      keywordHit: found.procedure.name.split(" ")[0].toLowerCase(),
      keywordIndex: "proc_lexical",
      vectorScore: 0.91,
      vectorIndex: "proc_vector",
      rerankScore: 0.94,
      fusion: "$rankFusion",
      candidates: 1,
      documents: docs,
    };
    const attribution = {
      engineer: ENGINEER.name,
      engineerId: ENGINEER.id,
      capturedAt: "2026-08-13",
      successRate: found.procedure.successRate,
      trials: found.procedure.trials,
      station: found.station.name,
    };
    if (next > steps.length) {
      return {
        ok: true,
        procedureId,
        procedureTitle: found.procedure.name,
        procedureCode: found.procedure.code,
        step: {
          index: steps.length,
          total: steps.length,
          instruction: "PROCEDURE COMPLETE — LOG OUTCOME ON THE LINE CARD.",
        },
        attribution,
        match,
      };
    }
    return {
      ok: true,
      procedureId,
      procedureTitle: found.procedure.name,
      procedureCode: found.procedure.code,
      step: { index: next, total: steps.length, instruction: steps[next - 1] },
      attribution,
      match,
    };
  }

  feedback(procedureId: string, worked: boolean): FeedbackResponse {
    const found = this.findProcedure(procedureId);
    if (!found) return { ok: false, successRate: 0, trials: 0 };
    found.procedure.trials += 1;
    if (worked) {
      const succ = found.procedure.successRate * (found.procedure.trials - 1) + 1;
      found.procedure.successRate = succ / found.procedure.trials;
    } else {
      const succ = found.procedure.successRate * (found.procedure.trials - 1);
      found.procedure.successRate = succ / found.procedure.trials;
    }
    return {
      ok: true,
      successRate: found.procedure.successRate,
      trials: found.procedure.trials,
    };
  }

  startInterview() {
    if (this.interviewStarted) return;
    this.interviewStarted = true;
    let acc = 0;
    for (const line of INTERVIEW_SCRIPT) {
      acc += line.delay;
      const t = window.setTimeout(() => {
        const row: TranscriptLine = { t: clock(), speaker: line.speaker, text: line.text };
        this.transcript.push(row);
        this.emit({ type: "transcript", ...row });
        if (line.capture) this.capture(CAPTURE_TARGET_ID);
      }, acc);
      this.timers.push(t);
    }
  }
}

export const mockStore = new MockStore();
