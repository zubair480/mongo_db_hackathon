import { useState } from "react";
import { useSuccessor } from "../store";
import { cx } from "../lib/format";

export function WipeControl() {
  const { memory, wipe, restore } = useSuccessor();
  const wiped = memory.state === "wiped";
  const [notice, setNotice] = useState<string | null>(null);

  return (
    <div className={cx("ablation", wiped && "is-wiped")}>
      {notice && !wiped ? <span className="wipe-notice">{notice}</span> : null}
      <button
        type="button"
        className="wipe-btn"
        title="This removes the procedures Successor has learned."
        onClick={() => {
          if (wiped) {
            void restore();
            setNotice("Knowledge restored.");
          } else {
            setNotice(null);
            void wipe();
          }
        }}
      >
        {wiped ? "Restore knowledge" : "Clear learned knowledge"}
      </button>
    </div>
  );
}
