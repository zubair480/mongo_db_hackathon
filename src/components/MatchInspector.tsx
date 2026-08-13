import type { MatchInspector as Match } from "../api/types";
import { cx, formatScore } from "../lib/format";

type Props = {
  match: Match | null;
  wiped: boolean;
};

export function MatchInspector({ match, wiped }: Props) {
  const dead = wiped || !match;
  const keyword = wiped ? "no hit" : (match?.keywordHit ?? "—");
  const vector = wiped ? "—" : formatScore(match?.vectorScore ?? null);
  const rerank = wiped ? "—" : formatScore(match?.rerankScore ?? null);

  return (
    <details className={cx("inspector", dead && "is-dead")}>
      <summary>
        <span className="insp-k">Match</span>
        <span className="insp-item">
          <span className="insp-lab">Keyword</span>
          <span className="mono">{keyword}</span>
        </span>
        <span className="insp-item">
          <span className="insp-lab">Vector</span>
          <span className="mono">{vector}</span>
        </span>
        <span className="insp-item">
          <span className="insp-lab">Rerank</span>
          <span className="mono">{rerank}</span>
        </span>
      </summary>
      <div className="insp-detail">
        <ScoreCell
          label="Keyword hit"
          op="$search"
          index={match?.keywordIndex ?? "proc_lexical"}
          value={keyword}
        />
        <ScoreCell
          label="Vector"
          op="$vectorSearch"
          index={match?.vectorIndex ?? "proc_vector"}
          value={vector}
        />
        <ScoreCell
          label="Rerank"
          op={match?.fusion ?? "$rankFusion"}
          index={`k=${match?.candidates ?? 0}`}
          value={rerank}
        />
      </div>
    </details>
  );
}

function ScoreCell({
  label,
  op,
  index,
  value,
}: {
  label: string;
  op: string;
  index: string;
  value: string;
}) {
  return (
    <div className="score-cell">
      <div className="score-label">{label}</div>
      <div className="score-val mono">{value}</div>
      <div className="score-op mono">{op}</div>
      <div className="score-idx">{index}</div>
    </div>
  );
}
