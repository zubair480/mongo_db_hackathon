import { useState, type FormEvent } from "react";
import { useSuccessor } from "../store";
import { MatchInspector } from "./MatchInspector";
import { formatAttribution } from "../lib/format";

export function WorkstationAgent() {
  const { station, queryResult, lastQuery, busy, runQuery, markStep, memory } = useSuccessor();
  const [q, setQ] = useState("tombstone 0402 after reflow");
  const wiped = memory.state === "wiped";
  const step = queryResult?.step;
  const done = step && step.instruction.startsWith("PROCEDURE COMPLETE");

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!q.trim() || busy) return;
    void runQuery(q.trim());
  }

  return (
    <div className="agent">
      <header className="agent-id">
        <div className="agent-k">This agent is</div>
        <div className="agent-name">{station.name}</div>
        <div className="agent-meta">
          Board rev {station.boardRev}
          <span className="dot">·</span>
          {station.line}
          <span className="dot">·</span>
          <span className="mono">{station.assetTag}</span>
        </div>
      </header>

      <form className="query" onSubmit={onSubmit}>
        <label className="query-k" htmlFor="op-q">
          Operator query
        </label>
        <div className="query-row">
          <input
            id="op-q"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Fault, part, or symptom"
            autoComplete="off"
            spellCheck={false}
          />
          <button type="submit" disabled={busy}>
            Pull
          </button>
        </div>
      </form>

      <section className="step-panel">
        <div className="step-hd">
          <span className="query-k">
            {step ? `Step ${step.index} of ${step.total}` : "Step"}
          </span>
          {queryResult?.procedureCode ? (
            <span className="code-tag">{queryResult.procedureCode}</span>
          ) : null}
        </div>

        {!queryResult ? (
          <div className="step-idle">Waiting for a query.</div>
        ) : wiped || queryResult.reason === "memory_wiped" ? (
          <div className="step-empty">
            <p>Memory is gone.</p>
            <p className="step-empty-sub">The procedures collection is empty. Nothing to serve at this station.</p>
          </div>
        ) : queryResult.reason === "no_match" ? (
          <div className="step-empty">No match in procedures.</div>
        ) : (
          <div key={step?.index} className="step-body">
            {lastQuery ? <div className="step-q">{lastQuery}</div> : null}
            <p className="step-txt">{step?.instruction}</p>
            {queryResult.attribution ? (
              <div className="attr">{formatAttribution(queryResult.attribution)}</div>
            ) : null}
            {step && !done ? (
              <div className="outcome">
                <button
                  type="button"
                  className="ok-btn"
                  disabled={busy}
                  onClick={() => void markStep(true)}
                >
                  Worked
                </button>
                <button
                  type="button"
                  className="bad-btn"
                  disabled={busy}
                  onClick={() => void markStep(false)}
                >
                  Did not work
                </button>
              </div>
            ) : null}
          </div>
        )}
      </section>

      <MatchInspector
        match={queryResult?.match ?? null}
        wiped={wiped || queryResult?.reason === "memory_wiped"}
      />
    </div>
  );
}
