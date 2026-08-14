import { ENGINEER } from "../api/fixtures";
import { useSuccessor } from "../store";
import { cx } from "../lib/format";

export function InterviewPlan() {
  const { topics, stats } = useSuccessor();

  return (
    <aside className="col col-plan">
      <header className="col-hd">
        <h2>Interview Plan</h2>
        <p className="col-sub">Topics Successor wants to learn from {ENGINEER.name}.</p>
      </header>

      <ol className="plan-list">
        {topics.map((topic) => (
          <li key={topic.id} className={cx("plan-item", `is-${topic.status}`)}>
            <span className="plan-mark" aria-hidden>
              {topic.status === "done" ? "âœ“" : topic.status === "current" ? "â†’" : "â—‹"}
            </span>
            <span className="plan-name">{topic.name}</span>
          </li>
        ))}
      </ol>

      <div className="plan-captured">
        <div className="plan-captured-k">Knowledge captured</div>
        <div className="plan-captured-v">
          <span key={stats.captured} className="counter-num">
            {stats.captured}
          </span>
          <span className="counter-total"> / {stats.total} procedures</span>
        </div>
      </div>
    </aside>
  );
}
