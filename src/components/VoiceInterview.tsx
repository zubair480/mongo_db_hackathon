import { ENGINEER } from "../api/fixtures";
import { voiceLabel } from "../copy";
import { cx, formatClock } from "../lib/format";
import { useSuccessor } from "../store";
import { Transcript } from "./Transcript";
import { Waveform } from "./Waveform";

export function VoiceInterview() {
  const {
    voice,
    question,
    topicTitle,
    paused,
    ready,
    confirmed,
    started,
    recordingMs,
    micOn,
    micError,
    toggleMic,
    startInterview,
    pauseInterview,
    resumeInterview,
    endInterview,
  } = useSuccessor();

  const displayVoice = !started || paused ? "paused" : voice;

  let prompt = "Press Start interview when Mei is ready.";
  if (started && ready && confirmed) prompt = "This procedure is saved.";
  else if (started && ready) prompt = "Does this look correct? Review the procedure on the right.";
  else if (started && question) prompt = `“${question}”`;
  else if (started) prompt = "Successor will ask the first question in a moment.";

  return (
    <section className="col col-voice">
      <header className="voice-hd">
        <div>
          <h1>{started ? `Interviewing ${ENGINEER.name}` : `Interview ${ENGINEER.name}`}</h1>
          <p className="lede">
            {ENGINEER.role} · {ENGINEER.area}
          </p>
        </div>
      </header>

      {!started ? (
        <div className="start-gate">
          <Waveform state="paused" />
          <div className="voice-status-label">Ready</div>
          <p className="start-copy">
            Successor will ask Mei about undocumented procedures. Recording will be processed by the
            voice service once the backend is connected.
          </p>
          <button type="button" className="ok-btn start-btn" onClick={startInterview}>
            Start interview
          </button>
        </div>
      ) : (
        <>
          <div className={cx("voice-status", `is-${displayVoice}`)}>
            <Waveform state={displayVoice} />
            <div className="voice-status-label">{voiceLabel(displayVoice)}</div>
          </div>

          <div className="rec-bar">
            <div className="rec-ind">
              <span className={cx("rec-dot", micOn && "on")} />
              <span>{micOn ? "Mic live" : paused ? "Paused" : "Mic off"}</span>
              <span className="mono rec-time">{formatClock(recordingMs)}</span>
            </div>
            <div className="rec-actions">
              <button type="button" className="ghost-btn" onClick={toggleMic}>
                {micOn ? "Stop mic" : "Start mic"}
              </button>
              <button
                type="button"
                className="ghost-btn"
                onClick={() => (paused ? resumeInterview() : pauseInterview())}
              >
                {paused ? "Resume" : "Pause"}
              </button>
              <button type="button" className="ghost-btn danger" onClick={endInterview}>
                End interview
              </button>
            </div>
          </div>

          {micError ? <p className="mic-error">{micError}</p> : null}
        </>
      )}

      <div className="current-topic">
        <div className="k">Current topic</div>
        <div className="current-topic-name">{topicTitle}</div>
      </div>

      <div className="current-q">
        <div className="k accent">Successor</div>
        <p className="current-q-text">{prompt}</p>
      </div>

      <Transcript />
    </section>
  );
}
