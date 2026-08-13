import { useEffect, useRef } from "react";
import { useSuccessor } from "../store";
import { cx } from "../lib/format";

export function Transcript() {
  const { transcript } = useSuccessor();
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [transcript.length]);

  return (
    <div className="transcript" ref={scroller}>
      {transcript.length === 0 ? (
        <div className="transcript-wait">Waiting for interview audio…</div>
      ) : (
        transcript.map((line, i) => (
          <div key={`${line.t}-${i}`} className={cx("t-line", `spk-${line.speaker}`)}>
            <span className="t-time">{line.t}</span>
            <span className="t-spk">{line.speaker}</span>
            <span className="t-txt">{line.text}</span>
          </div>
        ))
      )}
    </div>
  );
}
