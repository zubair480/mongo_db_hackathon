import type { MatchInspector as Match } from "../api/types";
import { cx, formatScore } from "../lib/format";

type Props = {
  match: Match | null;
  wiped: boolean;
};

export function MatchInspector({ match, wiped }: Props) {
  const hasHit = Boolean(!wiped && match && (match.keywordHit || match.vectorScore != null));
  const summary = wiped
    ? "Successor hasn't learned this procedure yet"
    : !match
      ? "Ask for help to see how Successor finds Mei's procedure"
      : hasHit
        ? "Matched to Mei's procedure"
        : "Successor hasn't learned this procedure yet";

  return (
    <details className={cx("inspector", (wiped || !hasHit) && "is-dead")}>
      <summary>
        <span className="insp-k">How did Successor find this?</span>
        <span className="insp-plain">{summary}</span>
      </summary>
      <div className="insp-detail">
        <ScoreCell label="Keyword match" value={wiped ? "—" : (match?.keywordHit ?? "—")} />
        <ScoreCell label="Semantic match" value={wiped ? "—" : formatScore(match?.vectorScore ?? null)} />
        <ScoreCell label="Relevance score" value={wiped ? "—" : formatScore(match?.rerankScore ?? null)} />
      </div>
    </details>
  );
}

function ScoreCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="score-cell">
      <div className="score-label">{label}</div>
      <div className="score-val mono">{value}</div>
    </div>
  );
}
