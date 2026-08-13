import { useSuccessor } from "../store";
import { cx } from "../lib/format";

const P_LABEL = { 1: "P1", 2: "P2", 3: "P3", 4: "P4" } as const;

export function GapQueue() {
  const { gaps, justCapturedId } = useSuccessor();

  return (
    <div className="gap-queue">
      {gaps.length === 0 ? (
        <div className="gap-empty">No gaps in queue</div>
      ) : (
        gaps.map((g) => (
          <div
            key={g.id}
            className={cx("gap-item", `pri-${g.priority}`, justCapturedId === g.id && "leaving")}
          >
            <span className="gap-pri">{P_LABEL[g.priority]}</span>
            <div className="gap-body">
              <div className="gap-code">
                <span className="mono">{g.code}</span>
                <span>{g.stationName}</span>
              </div>
              <div className="gap-name">{g.name}</div>
            </div>
          </div>
        ))
      )}
    </div>
  );
}
