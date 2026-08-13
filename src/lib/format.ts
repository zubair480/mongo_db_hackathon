export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function pct(rate: number): string {
  return `${Math.round(rate * 100)}%`;
}

export function formatScore(n: number | null): string {
  if (n === null) return "—";
  return n.toFixed(3);
}

export function formatAttribution(a: {
  engineer: string;
  capturedAt: string;
  successRate: number;
  trials: number;
}): string {
  const surname = a.engineer.trim().split(/\s+/).pop() ?? a.engineer;
  const dt = new Date(`${a.capturedAt}T00:00:00`);
  const when = Number.isNaN(dt.getTime())
    ? a.capturedAt
    : dt.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  if (a.trials === 0) return `${surname}, captured ${when}, unproven`;
  const ok = Math.round(a.successRate * a.trials);
  return `${surname}, captured ${when}, ${ok} of ${a.trials}`;
}
