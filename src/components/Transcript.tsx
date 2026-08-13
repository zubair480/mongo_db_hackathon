import { useEffect, useRef, useState } from "react";
import { useSuccessor } from "../store";
import { speakerLabel } from "../copy";
import { cx } from "../lib/format";

export function Transcript() {
  const { transcript, editingTranscriptId, startEditingTranscript, saveTranscript, cancelEditTranscript } =
    useSuccessor();
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [transcript.length]);

  return (
    <div className="transcript-wrap">
      <div className="k">Live transcript</div>
      <div className="transcript" ref={scroller}>
        {transcript.length === 0 ? (
          <div className="transcript-wait">
            The live transcript will appear here after the interview starts.
          </div>
        ) : (
          transcript.map((line) => (
            <div key={line.id} className={cx("t-line", `spk-${line.speaker}`)}>
              <div className="t-meta">
                <div className="t-spk">{speakerLabel(line.speaker)}</div>
                {line.speaker === "ENG" && editingTranscriptId !== line.id ? (
                  <button type="button" className="text-btn" onClick={() => startEditingTranscript(line.id)}>
                    Edit
                  </button>
                ) : null}
              </div>
              {editingTranscriptId === line.id ? (
                <TranscriptEditor
                  initial={line.text}
                  onSave={(text) => saveTranscript(line.id, text)}
                  onCancel={cancelEditTranscript}
                />
              ) : (
                <div className="t-txt">“{line.text}”</div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function TranscriptEditor({
  initial,
  onSave,
  onCancel,
}: {
  initial: string;
  onSave: (text: string) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState(initial);

  return (
    <form
      className="inline-edit"
      onSubmit={(e) => {
        e.preventDefault();
        const next = text.trim();
        if (next) onSave(next);
      }}
    >
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} autoFocus />
      <div className="inline-edit-actions">
        <button type="submit" className="ok-btn">
          Save
        </button>
        <button type="button" className="ghost-btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
