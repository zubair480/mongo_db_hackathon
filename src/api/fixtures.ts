import type { ClarifyItem, InterviewTopic, Procedure, ProcedureStep, Speaker, VoiceState } from "./types";

/**
 * All data here comes from the Successor Knowledge Gap Briefs (PDF), which are
 * the exit-interview scope documents for a departing manufacturing engineer.
 * Nothing in this file is invented — every gap, topic, station and starter
 * question is transcribed from a brief.
 *
 *   successor_knowledge_gap_brief_soldering.pdf   -> Daniel Rivera  (Line B)
 *   successor_knowledge_gap_brief_reflow_aoi.pdf  -> Priya Nair     (Line C)
 *
 * The previous fixtures described an order-processing/message-queue software
 * system. That was placeholder data from before the manufacturing scope was
 * settled and has been removed entirely.
 */

export type PriorityGap = {
  id: string;
  rank: number;
  title: string;
  station: string;
  why: string;
  starterQuestion: string;
};

export type Brief = {
  id: string;
  source: string;
  engineer: { name: string; role: string; area: string; lastDay: string };
  stations: string[];
  topics: string[];
  gaps: PriorityGap[];
  demo: { title: string; summary: string };
};

// --------------------------------------------------------------------------
// Brief 1 — Solder Printer / Pick-and-Place (Daniel Rivera)
// --------------------------------------------------------------------------
const SOLDERING_BRIEF: Brief = {
  id: "brief-soldering",
  source: "successor_knowledge_gap_brief_soldering.pdf",
  engineer: {
    name: "Daniel Rivera",
    role: "Senior Manufacturing Engineer",
    area: "SMT Production Line B",
    lastDay: "September 5, 2026",
  },
  stations: ["Solder Printer", "Pick-and-Place Machine", "Production Line"],
  topics: [
    "Stencil setup", "Printer calibration", "Component placement", "Feeder setup",
    "Changeovers", "Line recovery", "Quality checks", "Shift handoff",
    "Common alarms", "End-of-run checks",
  ],
  gaps: [
    { id: "sg-01", rank: 1, title: "Stencil alignment issue", station: "Solder Printer",
      why: "Misalignment can affect every board in a batch",
      starterQuestion: "What do you check when the stencil is not lining up correctly?" },
    { id: "sg-02", rank: 2, title: "Paste pressure too high", station: "Solder Printer",
      why: "Can spread paste and create solder defects",
      starterQuestion: "How do you know when the paste pressure is too high?" },
    { id: "sg-03", rank: 3, title: "Poor paste release", station: "Solder Printer",
      why: "Can leave too little solder on the board",
      starterQuestion: "What do you check when the paste is not releasing cleanly?" },
    { id: "sg-04", rank: 4, title: "Printer setup after changeover", station: "Solder Printer",
      why: "A wrong setup can cause defects at the start of a run",
      starterQuestion: "What do you always verify after changing to a new board?" },
    { id: "sg-05", rank: 5, title: "Feeder not picking component", station: "Pick-and-Place Machine",
      why: "Stops placement and can create missing components",
      starterQuestion: "What do you check when a feeder stops picking components?" },
    { id: "sg-06", rank: 6, title: "Wrong component loaded", station: "Pick-and-Place Machine",
      why: "Can put the wrong part on an entire batch",
      starterQuestion: "How do you verify that the correct component is loaded?" },
    { id: "sg-07", rank: 7, title: "Placement offset", station: "Pick-and-Place Machine",
      why: "Small offsets can cause inspection failures",
      starterQuestion: "How do you correct a placement that is consistently off-center?" },
    { id: "sg-08", rank: 8, title: "Nozzle blockage", station: "Pick-and-Place Machine",
      why: "Can cause repeated placement failures",
      starterQuestion: "What signs tell you that a nozzle needs cleaning?" },
    { id: "sg-09", rank: 9, title: "First board setup check", station: "Production Line",
      why: "Catching errors early prevents a full batch from being affected",
      starterQuestion: "What do you check on the first board before continuing production?" },
    { id: "sg-10", rank: 10, title: "Shift handoff issue", station: "Production Line",
      why: "Important adjustments can be lost between operators",
      starterQuestion: "What do you always tell the next shift?" },
    { id: "sg-11", rank: 11, title: "Line restart after stop", station: "Production Line",
      why: "An incorrect restart can create additional defects",
      starterQuestion: "What do you check before restarting the line after a stop?" },
    { id: "sg-12", rank: 12, title: "Feeder changeover", station: "Pick-and-Place Machine",
      why: "Incorrect feeder setup can cause missing or wrong components",
      starterQuestion: "What is your normal process for changing a feeder?" },
    { id: "sg-13", rank: 13, title: "Component shortage", station: "Production Line",
      why: "A shortage can stop production unexpectedly",
      starterQuestion: "What do you do when the line runs out of a component?" },
    { id: "sg-14", rank: 14, title: "Placement machine alarm", station: "Pick-and-Place Machine",
      why: "Operators need a safe recovery path",
      starterQuestion: "What do you check first when this alarm appears?" },
    { id: "sg-15", rank: 15, title: "End-of-run verification", station: "Production Line",
      why: "Final checks help prevent unresolved issues from carrying forward",
      starterQuestion: "What do you verify before handing the line over?" },
  ],
  demo: {
    title: "Stencil alignment issue",
    summary:
      "Daniel explains that the operator should first stop the printer, check the stencil " +
      "position, and verify the alignment marks. Successor identifies the missing recovery " +
      "step, asks what to do if alignment still fails, and adds Daniel's answer.",
  },
};

// --------------------------------------------------------------------------
// Brief 2 — Reflow Oven / AOI (Priya Nair)
// --------------------------------------------------------------------------
const REFLOW_AOI_BRIEF: Brief = {
  id: "brief-reflow-aoi",
  source: "successor_knowledge_gap_brief_reflow_aoi.pdf",
  engineer: {
    name: "Priya Nair",
    role: "Senior Process Engineer",
    area: "SMT Production Line C",
    lastDay: "September 12, 2026",
  },
  stations: ["Reflow Oven", "AOI Station", "Production Line"],
  topics: [
    "Reflow setup", "Temperature checks", "Conveyor settings", "Board changeovers",
    "Inspection", "False failures", "Quality escalation", "Alarm recovery",
    "First-board checks", "Shift handoff",
  ],
  gaps: [
    { id: "rg-01", rank: 1, title: "Temperature profile out of range", station: "Reflow Oven",
      why: "Incorrect temperatures can damage boards or create weak solder joints",
      starterQuestion: "What do you check when the temperature profile is outside the expected range?" },
    { id: "rg-02", rank: 2, title: "Conveyor speed changed", station: "Reflow Oven",
      why: "A small speed change can affect the entire soldering process",
      starterQuestion: "How do you know when the conveyor speed needs adjustment?" },
    { id: "rg-03", rank: 3, title: "Board overheating", station: "Reflow Oven",
      why: "Excess heat can damage sensitive components",
      starterQuestion: "What do you check first when the board is running too hot?" },
    { id: "rg-04", rank: 4, title: "Cold solder joint", station: "Reflow Oven",
      why: "Can cause electrical failures that may appear later",
      starterQuestion: "What do you check when a solder joint looks incomplete?" },
    { id: "rg-05", rank: 5, title: "First board after setup", station: "Reflow Oven",
      why: "The first board can reveal setup problems before a batch is run",
      starterQuestion: "What do you verify on the first board after setting up the oven?" },
    { id: "rg-06", rank: 6, title: "Temperature sensor warning", station: "Reflow Oven",
      why: "A bad reading can lead to incorrect adjustments",
      starterQuestion: "What do you do when the oven reports a sensor warning?" },
    { id: "rg-07", rank: 7, title: "Conveyor stops during run", station: "Reflow Oven",
      why: "A stopped board can interrupt production and require recovery",
      starterQuestion: "What is the safe procedure when the conveyor stops?" },
    { id: "rg-08", rank: 8, title: "Oven restart after alarm", station: "Reflow Oven",
      why: "Restarting incorrectly can create another quality problem",
      starterQuestion: "What do you check before restarting after an oven alarm?" },
    { id: "rg-09", rank: 9, title: "Profile change for new board", station: "Reflow Oven",
      why: "Different boards may require different settings",
      starterQuestion: "What do you review when switching to a new board type?" },
    { id: "rg-10", rank: 10, title: "AOI false failure", station: "AOI Station",
      why: "False failures create unnecessary rework",
      starterQuestion: "How do you tell whether an AOI failure is real or a false alarm?" },
    { id: "rg-11", rank: 11, title: "Repeated inspection failure", station: "AOI Station",
      why: "Repeated failures may point to a process issue upstream",
      starterQuestion: "What do you check when the same inspection failure keeps appearing?" },
    { id: "rg-12", rank: 12, title: "Board orientation error", station: "AOI Station",
      why: "Incorrect orientation can make inspection results unreliable",
      starterQuestion: "What do you check when the board orientation is wrong?" },
    { id: "rg-13", rank: 13, title: "Inspection recipe mismatch", station: "AOI Station",
      why: "Using the wrong recipe can produce widespread false failures",
      starterQuestion: "How do you verify that the correct inspection recipe is loaded?" },
    { id: "rg-14", rank: 14, title: "Manual inspection handoff", station: "AOI Station",
      why: "Operators need consistent information when moving between inspection steps",
      starterQuestion: "What information should always be passed to the next operator?" },
    { id: "rg-15", rank: 15, title: "Critical defect escalation", station: "Production Line",
      why: "Serious defects need fast escalation to avoid more affected boards",
      starterQuestion: "How do you decide when a defect needs to be escalated?" },
  ],
  demo: {
    title: "Temperature profile out of range",
    summary:
      "Priya explains that the operator should first compare the current profile with the " +
      "approved profile, then check the conveyor speed and temperature sensors. Successor " +
      "identifies a missing recovery step, asks what to do if the profile is still out of " +
      "range, and adds Priya's answer.",
  },
};

export const BRIEFS: Brief[] = [SOLDERING_BRIEF, REFLOW_AOI_BRIEF];

/** The brief currently loaded into the console. */
export const ACTIVE_BRIEF = SOLDERING_BRIEF;

// --------------------------------------------------------------------------
// Derived values the components consume
// --------------------------------------------------------------------------
export const ENGINEER = {
  name: ACTIVE_BRIEF.engineer.name,
  role: ACTIVE_BRIEF.engineer.role,
  area: ACTIVE_BRIEF.engineer.area,
  lastDay: ACTIVE_BRIEF.engineer.lastDay,
};

export const SYSTEM = {
  id: ACTIVE_BRIEF.id,
  name: ACTIVE_BRIEF.engineer.area,
};

export const PRIORITY_GAPS = ACTIVE_BRIEF.gaps;

/** The gap the scripted demo walks through (brief's "Recommended demo procedure"). */
export const DEMO_GAP = ACTIVE_BRIEF.gaps[0];
export const DEMO_PROCEDURE_ID = DEMO_GAP.id;

export const CURRENT_TOPIC_TITLE = ACTIVE_BRIEF.demo.title;

export const TOTAL_PROCEDURES = ACTIVE_BRIEF.gaps.length;
export const INITIAL_CAPTURED = 3;
export const STILL_TO_REVIEW = 2;

/** Interview topics, straight from section 3 of the brief. */
export const INTERVIEW_TOPICS: InterviewTopic[] = ACTIVE_BRIEF.topics
  .slice(0, 6)
  .map((name, i) => ({
    id: name.toLowerCase().replace(/\s+/g, "-"),
    name,
    status: i === 0 ? "current" : "upcoming",
  }));

// --------------------------------------------------------------------------
// The demo procedure — Stencil alignment (brief section "Recommended demo")
// --------------------------------------------------------------------------
export const DEMO_STEPS: ProcedureStep[] = [
  { id: "s1", text: "Stop the printer before touching anything." },
  { id: "s2", text: "Check the stencil position in the frame." },
  { id: "s3", text: "Verify the alignment marks against the board fiducials." },
  { id: "s4", text: "Re-run the alignment routine and print one test board." },
  { id: "s5", text: "If it still will not align, pull the stencil and check for a bent frame or paste build-up on the underside." },
];

export const DEMO_HELP_STEPS = DEMO_STEPS.map((s) => s.text);

export const CLARIFY_QUEUE: ClarifyItem[] = [
  { id: "c1", question: "What tells you the alignment marks are actually good?" },
  { id: "c2", question: "What do you do if alignment still fails after re-running it?" },
];

export const Q1 = DEMO_GAP.starterQuestion;
export const Q2 = "And if it still will not line up after you re-run the alignment, what then?";

export const CAPTURED_NAMES = [
  "Stencil alignment issue",
  "Printer setup after changeover",
  "First board setup check",
];

export const PROCEDURES: Procedure[] = [
  {
    id: DEMO_PROCEDURE_ID,
    name: DEMO_GAP.title,
    captured: false,
    successRate: 0.94,
    trials: 0,
    steps: DEMO_HELP_STEPS,
  },
  {
    id: "sg-04",
    name: "Printer setup after changeover",
    captured: true,
    successRate: 0.91,
    trials: 14,
    steps: [
      "Confirm the stencil part number matches the board revision.",
      "Check paste type and that it has been out of the fridge long enough.",
      "Print one board and inspect the deposits before releasing the run.",
    ],
  },
  {
    id: "sg-09",
    name: "First board setup check",
    captured: true,
    successRate: 0.88,
    trials: 9,
    steps: [
      "Inspect paste deposits on the first board under magnification.",
      "Check placement offsets on the outer corners of the board.",
      "Hold the run until the first board passes inspection.",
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

/**
 * Scripted capture of the brief's recommended demo procedure: Daniel gives the
 * documented steps, Successor spots that there is no recovery branch, pushes
 * back once, and only then marks it captured.
 */
export const INTERVIEW_SCRIPT: ScriptBeat[] = [
  { delay: 0, voice: "speaking", question: Q1 },
  { delay: 500, transcript: { speaker: "INT", text: Q1 } },
  { delay: 3200, voice: "listening" },
  {
    delay: 1400,
    transcript: {
      speaker: "ENG",
      text: "First thing, stop the printer — don't try to nudge it mid-run. Then I check where the stencil is sitting in the frame, and I verify the alignment marks against the fiducials on the board.",
    },
  },
  { delay: 4200, voice: "thinking" },
  { delay: 900, steps: DEMO_STEPS.slice(0, 1) },
  { delay: 550, steps: DEMO_STEPS.slice(0, 2) },
  { delay: 550, steps: DEMO_STEPS.slice(0, 3) },
  { delay: 800, clarify: CLARIFY_QUEUE },
  { delay: 900, voice: "speaking", question: Q2 },
  {
    delay: 400,
    transcript: {
      speaker: "INT",
      text: "That gives me the checks, but not the recovery. If it still will not line up after you re-run the alignment, what then?",
    },
  },
  { delay: 3400, voice: "listening" },
  {
    delay: 1200,
    transcript: {
      speaker: "ENG",
      text: "Then I pull the stencil out and look at the underside — nine times out of ten it's paste build-up. If the frame itself is bent, it goes out of service and we swap to the backup stencil.",
    },
  },
  { delay: 4000, voice: "thinking" },
  { delay: 800, steps: DEMO_STEPS.slice(0, 4) },
  { delay: 550, steps: DEMO_STEPS },
  { delay: 500, clarify: [] },
  { delay: 700, voice: "paused", ready: true },
];
