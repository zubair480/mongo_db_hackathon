import { CoverageMap } from "./CoverageMap";
import { GapQueue } from "./GapQueue";
import { Panel } from "./Panel";
import { Transcript } from "./Transcript";
import { useSuccessor } from "../store";

export function InterviewConsole() {
  const { coverage, justCapturedId, transcript } = useSuccessor();
  const live = transcript.length > 0;

  return (
    <div className="interview">
      <div className="interview-hd">
        <h1>Exit interview</h1>
        <div className="interview-status">
          <span className={live ? "live-dot on" : "live-dot"} />
          <span className="status-label">
            {justCapturedId ? "Captured" : live ? "Live" : "Standby"}
          </span>
          <span key={coverage.captured} className="counter-num">
            {coverage.captured}
          </span>
          <span className="counter-total">/{coverage.total}</span>
        </div>
      </div>

      <div className="interview-body">
        <Panel title="Transcript" className="tx-panel">
          <Transcript />
        </Panel>

        <Panel title="Coverage" className="map-panel">
          <CoverageMap />
        </Panel>

        <Panel title="Gap queue" className="gap-panel">
          <GapQueue />
        </Panel>
      </div>
    </div>
  );
}
