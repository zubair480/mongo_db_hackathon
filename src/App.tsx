import { InterviewConsole } from "./components/InterviewConsole";
import { WipeControl } from "./components/WipeControl";
import { WorkstationAgent } from "./components/WorkstationAgent";
import { api } from "./api/client";
import { ENGINEER } from "./api/fixtures";

export default function App() {
  return (
    <div className="shell">
      <header className="chrome">
        <div className="brand">
          <div className="brand-mark">Successor</div>
          <div className="brand-sub">
            Knowledge transfer
            <span className="dot">·</span>
            {ENGINEER.name}
            <span className="dot">·</span>
            <span className="mono">{ENGINEER.id}</span>
          </div>
        </div>
        <span className={api.useMock ? "mode-pill fixture" : "mode-pill live"}>
          {api.useMock ? "Fixture" : "Live API"}
        </span>
      </header>

      <main className="surfaces">
        <InterviewConsole />
        <aside className="agent-surface">
          <WorkstationAgent />
          <WipeControl />
        </aside>
      </main>
    </div>
  );
}
