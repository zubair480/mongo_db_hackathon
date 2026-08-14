import { ENGINEER } from "../api/fixtures";
import { useSuccessor } from "../store";
import { cx } from "../lib/format";

export function LearnedPanel() {
  const {
    steps,
    clarify,
    ready,
    confirmed,
    topicTitle,
    editingSteps,
    confirmProcedure,
    startEditingSteps,
    updateStep,
  } = useSuccessor();

  return (
    <aside className="col col-learn">
      <header className="col-hd">
        <h2>What I'm Learning</h2>
        <p className="col-sub">Successor turns {ENGINEER.name}'s answers into useful procedures.</p>
      </header>

      {steps.length === 0 && !ready ? (
        <p className="learn-idle">As Mei talks, her steps will appear here.</p>
      ) : (
        <div className="learned-proc">
          <h3>{topicTitle}</h3>
          <ol className="step-list">
            {steps.map((step, i) => (
              <li key={step.id} className="learned-step">
                <span className="step-check">âœ“</span>
                <div className="learned-step-body">
                  <div className="step-k">Step {i + 1}</div>
                  {editingSteps ? (
                    <input
                      className="step-edit"
                      value={step.text}
                      onChange={(e) => updateStep(step.id, e.target.value)}
                    />
                  ) : (
                    <div className="step-t">{step.text}</div>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}

      {clarify.length > 0 ? (
        <div className="clarify">
          <div className="clarify-hd">âš  Need to clarify</div>
          <ul>
            {clarify.map((item) => (
              <li key={item.id}>{item.question}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {ready ? (
        <div className={cx("capture-box", confirmed && "is-saved")}>
          <div className="capture-k">âœ“ Procedure captured</div>
          <div className="capture-title">{topicTitle}</div>
          <div className="capture-meta">{steps.length} steps captured.</div>
          {confirmed ? (
            <p className="capture-ok">Mei confirmed this procedure. It is ready to help the next engineer.</p>
          ) : (
            <>
              <p className="capture-ask">Does this look correct?</p>
              <div className="capture-actions">
                <button type="button" className="ok-btn" onClick={confirmProcedure}>
                  Confirm
                </button>
                <button type="button" className="ghost-btn" onClick={startEditingSteps}>
                  Edit
                </button>
              </div>
            </>
          )}
        </div>
      ) : null}
    </aside>
  );
}
