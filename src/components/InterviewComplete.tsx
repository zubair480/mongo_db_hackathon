import { ENGINEER } from "../api/fixtures";
import { useSuccessor } from "../store";

export function InterviewComplete() {
  const { stats, setView, replayInterview } = useSuccessor();

  return (
    <div className="complete">
      <p className="complete-k">Knowledge Transfer Complete</p>
      <h1>{ENGINEER.name}</h1>
      <p className="lede">
        {ENGINEER.role}
        <br />
        {ENGINEER.area}
      </p>

      <div className="complete-stats">
        <div>
          <div className="k">Captured</div>
          <div className="complete-n">{stats.captured} procedures</div>
        </div>
        <div>
          <div className="k">Still to review</div>
          <div className="complete-n">{stats.stillToReview} procedures</div>
        </div>
      </div>

      <ul className="complete-list">
        {stats.capturedNames.map((name) => (
          <li key={name}>
            <span className="plan-mark">✓</span>
            {name}
          </li>
        ))}
      </ul>

      <div className="complete-actions">
        <button type="button" className="ok-btn" onClick={() => setView("help")}>
          Review knowledge
        </button>
        <button type="button" className="ghost-btn" onClick={replayInterview}>
          New interview
        </button>
      </div>
    </div>
  );
}
