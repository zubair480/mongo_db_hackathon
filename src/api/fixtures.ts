import type { Priority, Procedure, Station, StationIdentity } from "./types";

export const ENGINEER = {
  name: "Mei Chen",
  id: "44821",
  role: "SMT process engineer",
  years: 11,
  lastDay: "2026-08-15",
};

export const THIS_AGENT: StationIdentity = {
  stationId: "reflow",
  name: "Reflow Oven 2",
  boardRev: "C",
  line: "SMT line A",
  assetTag: "RF-OVEN-02",
};

export const CAPTURE_TARGET_ID = "RF-07";
export const TOTAL_PROCEDURES = 60;
export const INITIAL_CAPTURED = 22;

type Row = [code: string, name: string, captured: boolean, priority: Priority, rate: number, trials: number];

function procs(rows: Row[]): Procedure[] {
  return rows.map(([code, name, captured, priority, successRate, trials]) => ({
    id: code,
    code,
    name,
    captured,
    priority,
    successRate,
    trials,
  }));
}

export const STATIONS: Station[] = [
  {
    id: "stencil",
    name: "STENCIL PRINT",
    short: "PRINT",
    procedures: procs([
      ["SP-01", "Stencil alignment to fiducials", true, 2, 0.96, 28],
      ["SP-02", "Paste type changeover SAC305 to SN100C", true, 2, 0.91, 11],
      ["SP-03", "Underscreen cleaning cycle", true, 3, 0.94, 40],
      ["SP-04", "Squeegee pressure for 0.4mm pitch", true, 1, 0.89, 17],
      ["SP-05", "Stencil damage inspection", true, 2, 0.97, 22],
      ["SP-06", "Board support and tooling pins", true, 3, 0.93, 9],
      ["SP-07", "Paste life / open time exceeded", true, 1, 0.88, 14],
      ["SP-08", "01005 brick definition", true, 1, 0.81, 8],
      ["SP-09", "Dual-print for RF shield", false, 2, 0, 0],
      ["SP-10", "Stencil tension check", false, 3, 0, 0],
    ]),
  },
  {
    id: "spi",
    name: "SPI",
    short: "SPI",
    procedures: procs([
      ["SI-01", "Height fail on QFN thermal pad", true, 1, 0.9, 19],
      ["SI-02", "Insufficient paste on 0402", true, 1, 0.92, 24],
      ["SI-03", "Bridging between QFP pins", true, 1, 0.87, 13],
      ["SI-04", "Offset greater than 25% of pad", true, 2, 0.95, 16],
      ["SI-05", "Area fail after stencil clean", true, 2, 0.91, 7],
      ["SI-06", "False fail on fiducial paste", true, 3, 0.84, 12],
      ["SI-07", "Volume spec for BGA 0.5mm", false, 1, 0, 0],
      ["SI-08", "SPI recipe for Board Rev C", false, 1, 0, 0],
    ]),
  },
  {
    id: "place",
    name: "PICK & PLACE",
    short: "PLACE",
    procedures: procs([
      ["PP-01", "Feeder setup 8mm tape", true, 3, 0.97, 31],
      ["PP-02", "Nozzle change 0402 vs QFN", true, 2, 0.93, 18],
      ["PP-03", "Fiducial teach Board Rev C", true, 1, 0.9, 6],
      ["PP-04", "Tombstone-prone 0402 placement", true, 1, 0.86, 15],
      ["PP-05", "Polarized cap orientation", true, 2, 0.98, 21],
      ["PP-06", "Nozzle crash recovery", false, 1, 0, 0],
      ["PP-07", "Tape peel-back adjustment", false, 2, 0, 0],
      ["PP-08", "Vision fail on unmarked MLCC", false, 2, 0, 0],
      ["PP-09", "Feeder jam 12mm", false, 2, 0, 0],
      ["PP-10", "Odd-form / hot-bar place", false, 3, 0, 0],
      ["PP-11", "01005 placement speed", false, 2, 0, 0],
      ["PP-12", "Skip-component after SPI reject", false, 1, 0, 0],
    ]),
  },
  {
    id: "reflow",
    name: "REFLOW OVEN",
    short: "REFLOW",
    procedures: procs([
      ["RF-01", "Profile load Board Rev C", true, 1, 0.94, 17],
      ["RF-02", "Nitrogen purge start", true, 2, 0.95, 20],
      ["RF-03", "Conveyor speed vs soak", false, 1, 0, 0],
      ["RF-04", "Peak temp 245C SAC305", false, 1, 0, 0],
      ["RF-05", "Zone 3 thermocouple drift", false, 1, 0, 0],
      ["RF-06", "BGA voiding reduction", false, 2, 0, 0],
      ["RF-07", "0402 tombstone recovery", false, 1, 0, 0],
      ["RF-08", "Double-sided reflow bottom side", false, 2, 0, 0],
      ["RF-09", "Cool-down rate for LED", false, 3, 0, 0],
      ["RF-10", "Oven chain slack", false, 3, 0, 0],
      ["RF-11", "Profile for thick Cu board", false, 2, 0, 0],
      ["RF-12", "Color change / over-reflow", false, 2, 0, 0],
    ]),
  },
  {
    id: "aoi",
    name: "AOI",
    short: "AOI",
    procedures: procs([
      ["AO-01", "False call on silk glare", true, 2, 0.83, 14],
      ["AO-02", "Lifted lead QFP", false, 1, 0, 0],
      ["AO-03", "Polarity mark on diode", false, 2, 0, 0],
      ["AO-04", "Solder ball criteria", false, 2, 0, 0],
      ["AO-05", "Missing 0402", false, 1, 0, 0],
      ["AO-06", "Offset after reflow", false, 2, 0, 0],
      ["AO-07", "Billboard / tombstone class", false, 1, 0, 0],
      ["AO-08", "Recipe clone Rev B to C", false, 2, 0, 0],
      ["AO-09", "Lighting calibration", false, 3, 0, 0],
      ["AO-10", "OCR on date code", false, 3, 0, 0],
    ]),
  },
  {
    id: "ict",
    name: "ICT / REWORK",
    short: "ICT",
    procedures: procs([
      ["IR-01", "False fail net N17", false, 1, 0, 0],
      ["IR-02", "Fixture pin contamination", false, 2, 0, 0],
      ["IR-03", "Hot air 0402 remove", false, 2, 0, 0],
      ["IR-04", "BGA reball / rework", false, 1, 0, 0],
      ["IR-05", "Conformal coat keep-out", false, 3, 0, 0],
      ["IR-06", "Flying probe vs ICT", false, 3, 0, 0],
      ["IR-07", "Program load Board Rev C", false, 1, 0, 0],
      ["IR-08", "Ground bounce on test", false, 2, 0, 0],
    ]),
  },
];

export const PROCEDURE_STEPS: Record<string, string[]> = {
  "RF-07": [
    "Pull the SPI log for this panel. Compare paste-brick height on both pads of the 0402 (C14 / C15, USB side). If the ground-side brick is more than 30% taller than the signal pad, this is a print issue — stop. Do not touch the oven.",
    "If the bricks are balanced, check pad geometry on Board Rev C: C14 and C15 ground pads tie into a copper pour with no thermal relief. Confirm against the CAD note before changing heat.",
    "On Oven 2, drop zone 3 setpoint by 5°C. Zone 3 has been drifting high on the last three shifts. Write the new setpoint on the oven card.",
    "Slow the conveyor one click (90 → 85 cm/min). Recheck soak time stays at or above 60 seconds on the profiler.",
    "If the next three panels still tombstone, swap the 0402 footprint to a 0.3 mm pad with thermal relief. Do not add more paste.",
  ],
  "RF-01": [
    "Confirm Board Rev C on the traveler. Rev B profile will over-soak the 0402s on this stackup.",
    "Load recipe RF-C-245 from the oven controller. Do not use the operator's last-run memory.",
    "Verify nitrogen is at 1000 ppm O2 or below before the first board enters zone 1.",
  ],
  "RF-02": [
    "Open the N2 valve at the drop behind Oven 2. Gauge should read 0.4 MPa.",
    "Wait until the analyzer on the oven hood reads ≤ 1000 ppm O2. Typical wait is 6 minutes from a cold start.",
    "If it has not reached spec in 10 minutes, check the rear coupling — it backs off after weekend PM.",
  ],
  "RF-05": [
    "Zone 3 thermocouple on Oven 2 drifts +4 to +7°C after hour 5 of a shift.",
    "Read the profiler, not the oven setpoint. If actual peak in zone 3 exceeds 252°C, drop the setpoint 5°C.",
    "Log the drift on the oven card. If it repeats two shifts running, call facilities — the TC is due.",
  ],
  "PP-04": [
    "0402s C14 and C15 tombstone if placed with the large pad toward the copper pour.",
    "Rotate placement 180° so the signal pad sees the iron first. Do not change paste volume here.",
    "Reduce placement speed one notch on that cluster only. Rest of the board stays at standard.",
  ],
  "SP-04": [
    "For 0.4 mm pitch QFP, squeegee pressure is 8 kg on this 29-inch stencil. 10 kg bricks the fine pitch.",
    "Print one board, send to SPI. If volume on QFP pins exceeds 120%, back off 1 kg and reprint.",
    "Do not change speed to compensate. Speed stays 40 mm/s.",
  ],
  "SI-02": [
    "Insufficient paste on 0402 is a stencil clog, not a pressure problem.",
    "Run an underscreen clean, then reprint. If it repeats, inspect apertures SP-08 / 01005 cluster with the glass.",
    "Do not bump squeegee pressure — that floods the QFP.",
  ],
};

export function fallbackSteps(name: string, station: string): string[] {
  return [
    `Confirm you are at ${station} and the traveler matches Board Rev C.`,
    `Execute: ${name}. Follow the line card; do not improvise offsets.`,
    `Verify the result on the next unit and log the outcome.`,
  ];
}

export const INTERVIEW_SCRIPT: { delay: number; speaker: "INT" | "ENG" | "SYS"; text: string; capture?: boolean }[] = [
  { delay: 400, speaker: "INT", text: "We are on reflow. Walk me through tombstoning on the 0402s after the oven." },
  { delay: 2200, speaker: "ENG", text: "Always the same parts. C14 and C15, USB side, Board Rev C. Every panel this week." },
  { delay: 2800, speaker: "INT", text: "Start from the top. What do you look at first?" },
  { delay: 2400, speaker: "ENG", text: "SPI log. If the paste brick on the ground pad is more than about 30 percent taller than the signal pad, that part is going to tombstone. That is a print issue. Leave the oven alone." },
  { delay: 3600, speaker: "INT", text: "And if SPI looks balanced?" },
  { delay: 2000, speaker: "ENG", text: "Then it is thermal. Those pads tie into a pour with no relief. Oven 2 zone 3 has been drifting high the last three shifts." },
  { delay: 3200, speaker: "ENG", text: "Drop zone 3 by five degrees, slow the belt one click, and if it still fails swap the footprint to a 0.3 mill pad with relief. Do not slap more paste on it." },
  { delay: 3000, speaker: "SYS", text: "PROCEDURE CAPTURED  RF-07  0402 TOMBSTONE RECOVERY", capture: true },
  { delay: 1600, speaker: "INT", text: "Captured. Next: zone 3 thermocouple drift — is that a separate procedure?" },
  { delay: 2400, speaker: "ENG", text: "Yes. After hour five the TC reads low and the actual peak is hot. Trust the profiler, not the setpoint." },
];
