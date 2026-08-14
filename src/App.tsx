import { ENGINEER } from "./api/fixtures";
import { api } from "./api/client";
import { InterviewConsole } from "./components/InterviewConsole";
import { GetHelp } from "./components/GetHelp";
import { useSuccessor } from "./store";
import { cx } from "./lib/format";

export default function App() {
  const { view, setView } = useSuccessor();

  return (
    <div className="shell">
      <header className="chrome">
        <div className="brand">
          <div className="brand-mark">Successor</div>
          <div className="brand-sub">
            {ENGINEER.name} is leaving. Successor is keeping their knowledge.
          </div>
        </div>

        <nav className="view-nav" aria-label="Product views" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={view === "interview"}
            className={cx("view-tab", view === "interview" && "is-on")}
            onClick={() => setView("interview")}
          >
            Interview
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={view === "help"}
            className={cx("view-tab", view === "help" && "is-on")}
            onClick={() => setView("help")}
          >
            Get Help
          </button>
        </nav>

        <span className={api.useMock ? "mode-pill fixture" : "mode-pill live"}>
          {api.useMock ? "Demo" : "Live"}
        </span>
      </header>

      <main className="surfaces">{view === "interview" ? <InterviewConsole /> : <GetHelp />}</main>
    </div>
  );
}
