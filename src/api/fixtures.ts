import type { ClarifyItem, InterviewTopic, Procedure, ProcedureStep, Speaker, VoiceState } from "./types";

export const ENGINEER = {
  name: "Mei Chen",
  role: "Senior Software Engineer",
  area: "Order Processing System",
};

export const SYSTEM = {
  id: "order-processing",
  name: "Order Processing System",
};

export const STUCK_ORDER_ID = "stuck-order";

export const CURRENT_TOPIC_TITLE = "Troubleshooting a stuck order";

export const INITIAL_CAPTURED = 22;
export const TOTAL_PROCEDURES = 60;
export const STILL_TO_REVIEW = 2;

export const INTERVIEW_TOPICS: InterviewTopic[] = [
  { id: "order-processing", name: "Order Processing", status: "done" },
  { id: "troubleshooting", name: "Troubleshooting", status: "current" },
  { id: "common-failures", name: "Common Failures", status: "upcoming" },
  { id: "recovery", name: "Recovery Procedures", status: "upcoming" },
  { id: "payment", name: "Payment Issues", status: "upcoming" },
  { id: "exceptions", name: "Important Exceptions", status: "upcoming" },
];

export const STUCK_ORDER_STEPS: ProcedureStep[] = [
  { id: "s1", text: "Check the Order API logs." },
  { id: "s2", text: "Check whether the order reached the message queue." },
  { id: "s3", text: "Check the Payment Service response." },
  { id: "s4", text: "Check message publishing logs." },
  { id: "s5", text: "Retry the order if it is safe to replay." },
];

export const STUCK_ORDER_HELP_STEPS = [
  "Check the Order API logs for an error.",
  "Check whether the order reached the message queue.",
  "Check the Payment Service response.",
  "Check the Order API's message publishing logs.",
  "Retry the order if the request is safe to replay.",
];

export const CLARIFY_QUEUE: ClarifyItem[] = [
  { id: "c1", question: "What happens if the order never reaches the queue?" },
  { id: "c2", question: "When is it safe to retry an order?" },
];

export const Q1 = "Tell me what you usually check when an order gets stuck after checkout.";
export const Q2 = "What should the engineer do if the order never reaches the queue?";

export const CAPTURED_NAMES = [
  "Troubleshooting a stuck order",
  "Payment confirmation failure",
  "Order retry procedure",
];

export const PROCEDURES: Procedure[] = [
  {
    id: STUCK_ORDER_ID,
    name: "Troubleshooting a Stuck Order",
    captured: false,
    successRate: 0.94,
    trials: 0,
    steps: STUCK_ORDER_HELP_STEPS,
  },
  {
    id: "payment-fail",
    name: "Payment confirmation failure",
    captured: true,
    successRate: 0.91,
    trials: 14,
    steps: [
      "Check whether Payment Service returned a confirmation id.",
      "If the request timed out, look up the payment by order id before charging again.",
      "Mark the order as paid only after Payment Service confirms success.",
    ],
  },
  {
    id: "order-retry",
    name: "Order retry procedure",
    captured: true,
    successRate: 0.88,
    trials: 9,
    steps: [
      "Confirm the original request has no payment side effects.",
      "Replay the order through the Order API using the same idempotency key.",
      "Watch the queue until a new message appears for that order id.",
    ],
  },
];

export type ScriptBeat = {
  delay: number;
  voice?: VoiceState;
  question?: string;
  transcript?: { speaker: Speaker; text: string };
  steps?: ProcedureStep[];
  clarify?: ClarifyItem[];
  ready?: boolean;
};

export const INTERVIEW_SCRIPT: ScriptBeat[] = [
  { delay: 0, voice: "speaking", question: Q1 },
  {
    delay: 500,
    transcript: { speaker: "INT", text: Q1 },
  },
  { delay: 3200, voice: "listening" },
  {
    delay: 1400,
    transcript: {
      speaker: "ENG",
      text: "First I check the Order API logs. If there's no error there, I check whether the message reached the queue. If the queue is fine, I check the Payment Service response.",
    },
  },
  { delay: 4200, voice: "thinking" },
  { delay: 900, steps: STUCK_ORDER_STEPS.slice(0, 1) },
  { delay: 550, steps: STUCK_ORDER_STEPS.slice(0, 2) },
  { delay: 550, steps: STUCK_ORDER_STEPS.slice(0, 3) },
  { delay: 800, clarify: CLARIFY_QUEUE },
  { delay: 900, voice: "speaking", question: Q2 },
  {
    delay: 400,
    transcript: {
      speaker: "INT",
      text: "And if the order never reaches the queue, what do you normally do?",
    },
  },
  { delay: 3400, voice: "listening" },
  {
    delay: 1200,
    transcript: {
      speaker: "ENG",
      text: "If it never reaches the queue, check the Order API's message publishing logs and retry the order if the request is safe to replay.",
    },
  },
  { delay: 4000, voice: "thinking" },
  { delay: 800, steps: STUCK_ORDER_STEPS.slice(0, 4) },
  { delay: 550, steps: STUCK_ORDER_STEPS },
  { delay: 500, clarify: [] },
  { delay: 700, voice: "paused", ready: true },
];
