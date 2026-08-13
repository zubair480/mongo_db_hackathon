import type { VoiceState } from "../api/types";

const BARS = 22;

export function Waveform({ state }: { state: VoiceState }) {
  return (
    <div className={`wave wave-${state}`} aria-hidden>
      {Array.from({ length: BARS }, (_, i) => (
        <span key={i} className="wave-bar" style={{ animationDelay: `${(i % 11) * 0.07}s` }} />
      ))}
    </div>
  );
}
