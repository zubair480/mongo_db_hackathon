import {
  CAPTURED_NAMES,
  ENGINEER,
  INITIAL_CAPTURED,
  INTERVIEW_SCRIPT,
  INTERVIEW_TOPICS,
  PROCEDURES,
  STILL_TO_REVIEW,
  DEMO_PROCEDURE_ID,
  TOTAL_PROCEDURES,
  CURRENT_TOPIC_TITLE,
  type ScriptBeat,
} from "./fixtures";
import type {
  ClarifyItem,
  FeedbackResponse,
  InterviewSnapshot,
  InterviewTopic,
  KnowledgeStats,
  MatchInspector,
  MemoryPayload,
  MemoryState,
  Procedure,
  ProcedureStep,
  QueryResponse,
  StreamEvent,
  TranscriptLine,
  VoiceState,
} from "./types";

type Handler = (event: StreamEvent) => void;

type TimedBeat = ScriptBeat & { at: number };

const TICK_MS = 100;

function cloneProcedures(list: Procedure[]): Procedure[] {
  return list.map((p) => ({ ...p, steps: [...p.steps] }));
}

function cloneTopics(list: InterviewTopic[]): InterviewTopic[] {
  return list.map((t) => ({ ...t }));
}

function compile(script: ScriptBeat[]): TimedBeat[] {
  let at = 0;
  return script.map((beat) => {
    at += beat.delay;
    return { ...beat, at };
  });
}

function emptyMatch(documents: number): MatchInspector {
  return {
    keywordHit: null,
    vectorScore: null,
    rerankScore: null,
    candidates: 0,
    documents,
  };
}

class MockStore {
  procedures: Procedure[] = cloneProcedures(PROCEDURES);
  topics: InterviewTopic[] = cloneTopics(INTERVIEW_TOPICS);
  transcript: TranscriptLine[] = [];
  steps: ProcedureStep[] = [];
  clarify: ClarifyItem[] = [];
  voice: VoiceState = "paused";
  question = "";
  topicTitle = CURRENT_TOPIC_TITLE;
  ready = false;
  confirmed = false;
  complete = false;
  paused = false;
  extraCaptured = INITIAL_CAPTURED - PROCEDURES.filter((p) => p.captured).length;
  memory: MemoryState = "live";
  backup: Procedure[] | null = null;
  handlers = new Set<Handler>();

  private timed = compile(INTERVIEW_SCRIPT);
  private fired = new Set<number>();
  private elapsed = 0;
  private ticker: number | null = null;
  private lineSeq = 0;
  private started = false;

  emit(event: StreamEvent) {
    this.handlers.forEach((h) => h(event));
  }

  subscribe(handler: Handler): () => void {
    this.handlers.add(handler);
    return () => this.handlers.delete(handler);
  }

  snapshot(): InterviewSnapshot {
    return {
      voice: this.paused || !this.started ? "paused" : this.voice,
      question: this.question,
      topicTitle: this.topicTitle,
      transcript: this.transcript.map((l) => ({ ...l })),
      steps: this.steps.map((s) => ({ ...s })),
      clarify: this.clarify.map((c) => ({ ...c })),
      ready: this.ready,
      confirmed: this.confirmed,
      complete: this.complete,
      paused: this.paused,
      started: this.started,
      topics: cloneTopics(this.topics),
      stats: this.stats(),
    };
  }

  stats(): KnowledgeStats {
    const named = this.procedures.filter((p) => p.captured).length;
    const captured = this.memory === "wiped" ? 0 : this.extraCaptured + named;
    return {
      captured,
      total: TOTAL_PROCEDURES,
      stillToReview: this.memory === "wiped" ? TOTAL_PROCEDURES : STILL_TO_REVIEW,
      capturedNames: this.confirmed ? CAPTURED_NAMES : CAPTURED_NAMES.slice(1),
    };
  }

  memoryPayload(): MemoryPayload {
    return {
      state: this.memory,
      documents: this.stats().captured,
    };
  }

  startInterview() {
    if (this.started || this.complete) return;
    this.started = true;
    this.paused = false;
    this.emit({ type: "interview_started" });
    this.startTicker();
  }

  pauseInterview() {
    if (!this.started || this.complete || this.paused) return;
    this.paused = true;
    this.stopTicker();
    this.emit({ type: "paused", paused: true });
    this.emit({ type: "voice", state: "paused" });
  }

  resumeInterview() {
    if (!this.started || this.complete || !this.paused) return;
    this.paused = false;
    this.emit({ type: "paused", paused: false });
    this.emit({ type: "voice", state: this.voice === "paused" ? "paused" : this.voice });
    if (!this.ready) this.startTicker();
  }

  endInterview() {
    if (!this.started || this.complete) return;
    this.stopTicker();
    this.paused = false;
    this.complete = true;
    this.voice = "paused";
    if (this.steps.length >= 5 && !this.confirmed) this.confirmProcedure(true);
    this.emit({ type: "voice", state: "paused" });
    this.emit({ type: "interview_ended", stats: this.stats() });
  }

  replayInterview() {
    this.stopTicker();
    this.procedures = cloneProcedures(PROCEDURES);
    this.topics = cloneTopics(INTERVIEW_TOPICS);
    this.transcript = [];
    this.steps = [];
    this.clarify = [];
    this.voice = "paused";
    this.question = "";
    this.topicTitle = CURRENT_TOPIC_TITLE;
    this.ready = false;
    this.confirmed = false;
    this.complete = false;
    this.paused = false;
    this.fired = new Set();
    this.elapsed = 0;
    this.lineSeq = 0;
    this.started = false;
    this.backup = null;
    this.memory = "live";
    this.emit({ type: "hydrate", ...this.snapshot() });
  }

  confirmProcedure(emit = true) {
    if (this.confirmed) return;
    const found = this.procedures.find((p) => p.id === DEMO_PROCEDURE_ID);
    if (found) found.captured = true;
    this.confirmed = true;
    this.ready = true;
    this.topics = this.topics.map((t) => {
      if (t.id === "troubleshooting") return { ...t, status: "done" as const };
      if (t.id === "common-failures") return { ...t, status: "current" as const };
      return t;
    });
    if (emit) {
      this.emit({
        type: "procedure_confirmed",
        stats: this.stats(),
        topics: cloneTopics(this.topics),
      });
    }
  }

  editTranscript(id: string, text: string) {
    const line = this.transcript.find((l) => l.id === id);
    if (!line) return;
    line.text = text;
  }

  editStep(id: string, text: string) {
    const step = this.steps.find((s) => s.id === id);
    if (!step) return;
    step.text = text;
    const proc = this.procedures.find((p) => p.id === DEMO_PROCEDURE_ID);
    if (proc) {
      const idx = this.steps.findIndex((s) => s.id === id);
      if (idx >= 0) proc.steps[idx] = text;
    }
  }

  wipe() {
    if (this.memory === "wiped") return this.memoryPayload();
    this.backup = cloneProcedures(this.procedures);
    this.memory = "wiped";
    const memory = this.memoryPayload();
    this.emit({ type: "memory", state: "wiped", documents: 0 });
    this.emit({ type: "snapshot", memory, stats: this.stats() });
    return memory;
  }

  restore() {
    if (this.memory !== "wiped" || !this.backup) return this.memoryPayload();
    this.procedures = cloneProcedures(this.backup);
    this.backup = null;
    this.memory = "live";
    const memory = this.memoryPayload();
    this.emit({ type: "memory", state: "live", documents: memory.documents });
    this.emit({ type: "snapshot", memory, stats: this.stats() });
    return memory;
  }

  query(query: string): QueryResponse {
    const docs = this.memoryPayload().documents;
    if (this.memory === "wiped") {
      return { ok: false, reason: "memory_wiped", match: emptyMatch(0) };
    }
    const q = query.trim().toLowerCase();
    if (!q) return { ok: false, reason: "no_match", match: emptyMatch(docs) };

    const captured = this.procedures.filter((p) => p.captured);
    if (/stencil|align|print|paste/.test(q) && !captured.some((p) => p.id === DEMO_PROCEDURE_ID)) {
      return { ok: false, reason: "no_match", match: emptyMatch(docs) };
    }
    const scored = captured.map((procedure) => {
      const hay = `${procedure.name} ${procedure.steps.join(" ")}`.toLowerCase();
      const tokens = q.split(/\s+/).filter((t) => t.length > 2);
      const hits = tokens.filter((t) => hay.includes(t));
      const keywordHit = hits[0] ?? (hay.includes(q) ? q : null);
      const nameOverlap = tokens.length ? hits.length / tokens.length : 0;
      let vector = Math.min(0.99, 0.4 + nameOverlap * 0.5 + (keywordHit ? 0.08 : 0));
      if (procedure.id === DEMO_PROCEDURE_ID && /stencil|align|print|paste|fiducial/.test(q)) {
        vector = Math.min(0.99, vector + 0.28);
      }
      const rerank = Math.min(0.99, vector * 0.7 + (keywordHit ? 0.2 : 0));
      return { procedure, keywordHit, vector, rerank };
    });

    scored.sort((a, b) => b.rerank - a.rerank);
    const best = scored[0];
    if (!best || best.rerank < 0.55) {
      return {
        ok: false,
        reason: "no_match",
        match: { ...emptyMatch(docs), candidates: Math.min(8, scored.length), documents: docs },
      };
    }

    return {
      ok: true,
      procedureId: best.procedure.id,
      procedureTitle: best.procedure.name,
      step: {
        index: 1,
        total: best.procedure.steps.length,
        instruction: best.procedure.steps[0],
      },
      attribution: {
        engineer: ENGINEER.name,
        capturedAt: "2026-08-13",
      },
      match: {
        keywordHit: best.keywordHit,
        vectorScore: Number(best.vector.toFixed(3)),
        rerankScore: Number(best.rerank.toFixed(3)),
        candidates: Math.min(8, scored.length),
        documents: docs,
      },
    };
  }

  nextStep(procedureId: string, currentIndex: number): QueryResponse {
    const docs = this.memoryPayload().documents;
    if (this.memory === "wiped") {
      return { ok: false, reason: "memory_wiped", match: emptyMatch(0) };
    }
    const found = this.procedures.find((p) => p.id === procedureId);
    if (!found || !found.captured) {
      return { ok: false, reason: "no_match", match: emptyMatch(docs) };
    }
    const steps = found.steps;
    const next = currentIndex + 1;
    const match: MatchInspector = {
      keywordHit: found.name.split(" ")[0].toLowerCase(),
      vectorScore: 0.91,
      rerankScore: 0.94,
      candidates: 1,
      documents: docs,
    };
    const attribution = { engineer: ENGINEER.name, capturedAt: "2026-08-13" };
    if (next > steps.length) {
      return {
        ok: true,
        procedureId,
        procedureTitle: found.name,
        step: {
          index: steps.length,
          total: steps.length,
          instruction: "That's the last step. You're done with this procedure.",
        },
        attribution,
        match,
      };
    }
    return {
      ok: true,
      procedureId,
      procedureTitle: found.name,
      step: { index: next, total: steps.length, instruction: steps[next - 1] },
      attribution,
      match,
    };
  }

  feedback(procedureId: string, worked: boolean): FeedbackResponse {
    const found = this.procedures.find((p) => p.id === procedureId);
    if (!found) return { ok: false, successRate: 0, trials: 0 };
    found.trials += 1;
    if (worked) {
      found.successRate = (found.successRate * (found.trials - 1) + 1) / found.trials;
    } else {
      found.successRate = (found.successRate * (found.trials - 1)) / found.trials;
    }
    return { ok: true, successRate: found.successRate, trials: found.trials };
  }

  private startTicker() {
    if (this.ticker != null || this.complete || this.ready) return;
    this.ticker = window.setInterval(() => this.tick(), TICK_MS);
    this.tick();
  }

  private stopTicker() {
    if (this.ticker == null) return;
    window.clearInterval(this.ticker);
    this.ticker = null;
  }

  private tick() {
    if (this.paused || this.complete) return;
    this.elapsed += TICK_MS;
    this.timed.forEach((beat, i) => {
      if (this.fired.has(i) || this.elapsed < beat.at) return;
      this.fired.add(i);
      this.apply(beat);
    });
  }

  private apply(beat: TimedBeat) {
    if (beat.voice) {
      this.voice = beat.voice;
      this.emit({ type: "voice", state: beat.voice });
    }
    if (beat.question) {
      this.question = beat.question;
      this.emit({ type: "question", text: beat.question });
    }
    if (beat.transcript) {
      this.lineSeq += 1;
      const line: TranscriptLine = {
        id: `line-${this.lineSeq}`,
        speaker: beat.transcript.speaker,
        text: beat.transcript.text,
      };
      this.transcript.push(line);
      this.emit({ type: "transcript", line });
    }
    if (beat.steps) {
      this.steps = beat.steps.map((s) => ({ ...s }));
      this.emit({ type: "steps", steps: this.steps.map((s) => ({ ...s })) });
    }
    if (beat.clarify) {
      this.clarify = beat.clarify.map((c) => ({ ...c }));
      this.emit({ type: "clarify", items: this.clarify.map((c) => ({ ...c })) });
    }
    if (beat.ready) {
      this.ready = true;
      this.voice = "paused";
      this.emit({ type: "voice", state: "paused" });
      this.emit({ type: "procedure_ready" });
      this.stopTicker();
    }
  }
}

export const mockStore = new MockStore();
