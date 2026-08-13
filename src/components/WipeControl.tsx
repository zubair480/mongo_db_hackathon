import { useSuccessor } from "../store";
import { cx } from "../lib/format";

export function WipeControl() {
  const { memory, wipe, restore } = useSuccessor();
  const wiped = memory.state === "wiped";

  return (
    <div className={cx("ablation", wiped && "is-wiped")}>
      <button
        type="button"
        className="wipe-btn"
        onClick={() => void (wiped ? restore() : wipe())}
      >
        {wiped ? "Restore backup" : "Wipe memory"}
      </button>
    </div>
  );
}
