import { useSuccessor } from "../store";
import { cx } from "../lib/format";

export function CoverageMap() {
  const { coverage, justCapturedId, memory } = useSuccessor();
  const wiped = memory.state === "wiped";

  return (
    <div className={cx("coverage", wiped && "is-wiped")}>
      <div className="station-grid">
        {coverage.stations.map((station) => (
          <div key={station.id} className="station-row">
            <div className="station-name">{station.short}</div>
            <div className="cells">
              {station.procedures.map((p) => (
                <div
                  key={p.id}
                  title={`${p.code} ${p.name}`}
                  className={cx(
                    "cell",
                    p.captured && "solid",
                    justCapturedId === p.id && "bloom",
                  )}
                />
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
