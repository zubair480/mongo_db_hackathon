import type { ReactNode } from "react";
import { cx } from "../lib/format";

type Props = {
  title: string;
  eyebrow?: string;
  status?: ReactNode;
  className?: string;
  children: ReactNode;
};

export function Panel({ title, eyebrow, status, className, children }: Props) {
  return (
    <section className={cx("panel", className)}>
      <header className="panel-hd">
        <div>
          {eyebrow ? <div className="panel-eye">{eyebrow}</div> : null}
          <h2>{title}</h2>
        </div>
        {status ? <div className="panel-status">{status}</div> : null}
      </header>
      <div className="panel-bd">{children}</div>
    </section>
  );
}
