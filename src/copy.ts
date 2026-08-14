import { ENGINEER } from "./api/fixtures";
import type { Speaker, VoiceState } from "./api/types";

export function speakerLabel(speaker: Speaker): string {
  return speaker === "ENG" ? ENGINEER.name : "Successor";
}

export function voiceLabel(state: VoiceState): string {
  switch (state) {
    case "listening":
      return "Listening";
    case "thinking":
      return "Thinking";
    case "speaking":
      return "Successor is speaking";
    case "paused":
      return "Paused";
  }
}
