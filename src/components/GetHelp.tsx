import { useState, type FormEvent } from "react";
import { DEMO_GAP, ENGINEER, SYSTEM } from "../api/fixtures";
import { useSuccessor } from "../store";
import { MatchInspector } from "./MatchInspector";
import { WipeControl } from "./WipeControl";

export function GetHelp() {
  const { queryResult, lastQuery, busy, runQuery, markStep, memory, confirmed } = useSuccessor();
  const [q, setQ] = useState(DEMO_GAP.starterQuestion);
  const wiped = memory.state === "wiped";
  const step = queryResult?.step;
  const done = Boolean(step && step.instruction.startsWith("That's the last step"));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!q.trim() || busy) return;
    void runQuery(q.trim());
  }

  return (
    <div className="help-screen">
      <div className="help-main">
        <header className="help-hd">
          <h1>Get Help</h1>
          <p className="lede">Ask Successor about a problem.</p>
        </header>

        <div className="help-context">
          <div className="k">Context</div>
          <div className="help-system">{SYSTEM.name}</div>
        </div>

        <form className="query" onSubmit={onSubmit}>
          <label className="query-k" htmlFor="op-q">
            What's the problem?
          </label>
          <div className="query-row">
            <input
              id="op-q"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="The stencil is not lining up correctly."
              autoComplete="off"
              spellCheck={false}
            />
            <button type="submit" disabled={busy}>
              Get help
            </button>
          </div>
        </form>

        <section className="step-panel">
          {!queryResult ? (
            <div className="step-idle">
              {confirmed
                ? `Ask about a line problem to see what ${ENGINEER.name} taught Successor.`
                : `After ${ENGINEER.name} confirms a procedure in the interview, you can ask for it here.`}
            </div>
          ) : wiped || queryResult.reason === "memory_wiped" ? (
            <div className="step-empty">
              <p>Successor hasn't learned this procedure yet.</p>
            </div>
          ) : queryResult.reason === "no_match" ? (
            <div className="step-empty">Successor hasn't learned this procedure yet.</div>
          ) : (
            <div key={step?.index} className="step-body">
              <div className="k accent">Here's what Mei recommends</div>
              {step && !done ? (
                <div className="step-pos">
                  Step {step.index} of {step.total}
                </div>
              ) : null}
              <p className="step-txt">{step?.instruction}</p>
              {lastQuery ? <div className="step-q">You asked: {lastQuery}</div> : null}
              {step && !done ? (
                <div className="outcome">
                  <button type="button" className="ok-btn" disabled={busy} onClick={() => void markStep(true)}>
                    It worked
                  </button>
                  <button type="button" className="bad-btn" disabled={busy} onClick={() => void markStep(false)}>
                    Didn't work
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
      <WipeControl />
    </div>
  );
}
