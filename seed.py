"""
seed.py — generate a realistic SMT fault taxonomy for "Successor".

Run AFTER schema.py (indexes first). From the project root, cmd.exe:

    set MONGODB_URI=mongodb+srv://user:pass@cluster.xxxx.mongodb.net/
    python seed.py

Produces:
  6 stations
  60 fault_classes (real SMT vocabulary)
  22 captured procedures attributed to Mei Chen
     - steps[], decision_criteria, >=1 failure branch each
  fix_attempts history -> non-trivial success rates (some 8/8, some 5/9)
  38 uncaptured fault classes = the coverage gaps
  1 consent doc + 1 interview_session stub for Mei

Idempotent: wipes + reseeds the seven data collections (leaves checkpoints alone).
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from db.embeddings import embed, using_real_embeddings
from db.mongo import get_db

random.seed(42)  # reproducible demo data
NOW = datetime(2026, 8, 13, tzinfo=timezone.utc)  # deterministic "now"
ENGINEER = "Mei Chen"


# --------------------------------------------------------------------------- #
# Stations
# --------------------------------------------------------------------------- #
STATIONS = [
    ("stn_stencil", "Stencil Printer", "DEK Horizon iX", "SP", "C"),
    ("stn_pnp", "Pick and Place", "Fuji NXT III", "PP", "C"),
    ("stn_reflow", "Reflow Oven", "Heller 1913 MK5", "RO", "C"),
    ("stn_aoi", "AOI", "Koh Young Zenith", "AOI", "C"),
    ("stn_selective", "Selective Solder", "ERSA Versaflow 4/55", "SS", "C"),
    ("stn_rework", "Rework", "Metcal APR5000", "RW", "C"),
]

# (name, component_names, captured?)  -- 10 per station, 22 captured total
FAULTS: dict[str, list[tuple[str, list[str], bool]]] = {
    "stn_stencil": [
        ("Solder bridging", ["QFN-32", "0402 caps", "fine-pitch QFP"], True),
        ("Stencil aperture clogging", ["0201 resistors", "micro-BGA"], True),
        ("Insufficient paste deposit", ["BGA-256", "QFN-48"], True),
        ("Paste smearing on board underside", ["stencil foil", "board edge"], True),
        ("Print misregistration / X-Y offset", ["fiducials", "0402 caps"], True),
        ("Poor gasketing / paste bleed", ["stencil foil", "PCB pads"], False),
        ("Squeegee streaking", ["squeegee blade", "solder paste"], False),
        ("Stencil tension loss", ["stencil frame", "mesh border"], False),
        ("Paste slump after print", ["0201 resistors", "fine-pitch pads"], False),
        ("Board support pin misplacement", ["support pins", "PCB underside"], False),
    ],
    "stn_pnp": [
        ("Feeder jam", ["8mm tape feeder", "0402 caps"], True),
        ("Nozzle pickup failure", ["nozzle 302", "QFN-32", "0201 resistors"], True),
        ("Component tombstoning at placement", ["0402 caps", "0201 resistors"], True),
        ("Placement offset / misalignment", ["BGA-256", "fiducials"], True),
        ("Vacuum leak on pickup head", ["vacuum line", "nozzle 401"], True),
        ("Part rotation (theta) error", ["QFP-100", "SOT-23"], False),
        ("Reel misindex / double feed", ["8mm tape feeder", "reel"], False),
        ("Nozzle clog", ["nozzle 302", "solder paste"], False),
        ("Wrong part loaded in feeder", ["feeder slot 14", "resistor reel"], False),
        ("Tape cover peel failure", ["carrier tape", "peel motor"], False),
    ],
    "stn_reflow": [
        ("Reflow profile drift", ["thermocouples", "SAC305 paste"], True),
        ("Tombstoning (thermal imbalance)", ["0402 caps", "0201 resistors"], True),
        ("Solder balling", ["QFN-48", "SAC305 paste"], True),
        ("Cold solder joint", ["BGA-256", "large ground plane"], True),
        ("Graping on fine-pitch", ["0201 resistors", "micro-BGA"], True),
        ("Head-in-pillow (HiP)", ["BGA-256", "PoP top package"], True),
        ("Voiding under BGA", ["BGA-256", "thermal pads"], False),
        ("Board warpage / dynamic warp", ["large PCB", "BGA-256"], False),
        ("Conveyor speed drift", ["conveyor chain", "edge rails"], False),
        ("Non-wetting / insufficient reflow", ["QFP-100", "ground pour"], False),
    ],
    "stn_aoi": [
        ("AOI false call", ["0402 caps", "QFN-32", "solder joints"], True),
        ("Escape / missed real defect", ["BGA-256", "fine-pitch QFP"], True),
        ("Lighting calibration drift", ["ring light", "coaxial LED"], True),
        ("Barcode / 2D read failure", ["DataMatrix label", "board serial"], False),
        ("Camera focus drift", ["camera head", "z-height"], False),
        ("Program library mismatch", ["component library", "board rev"], False),
        ("Shadowing false call", ["tall connectors", "shielding can"], False),
        ("Polarity misjudgment", ["tantalum caps", "diodes"], False),
        ("Golden reference board drift", ["reference board", "calibration"], False),
        ("Conveyor jam at inspect", ["conveyor belt", "stopper"], False),
    ],
    "stn_selective": [
        ("Selective solder bridging", ["through-hole connector", "0.1in header"], True),
        ("Insufficient hole fill", ["PTH connector", "ground plane pins"], True),
        ("Wicking up component lead", ["THT lead", "via barrel"], True),
        ("Dross buildup in nozzle", ["solder pot", "wave nozzle"], False),
        ("Insufficient flux application", ["flux nozzle", "PTH pads"], False),
        ("Nozzle blockage", ["wave nozzle", "solder pot"], False),
        ("Icicle / spike formation", ["THT lead", "solder wave"], False),
        ("Nozzle wetting failure", ["wave nozzle", "titanium tip"], False),
        ("Solder skips on joints", ["PTH pads", "connector pins"], False),
        ("Through-hole thermal insufficient", ["ground plane pins", "preheater"], False),
    ],
    "stn_rework": [
        ("Pad lift during rework", ["BGA-256", "PCB pad"], False),
        ("Overheating / charring", ["hot air nozzle", "PCB laminate"], False),
        ("Adjacent component reflow", ["0402 caps", "neighbor parts"], False),
        ("Insufficient reheat", ["BGA-256", "solder balls"], False),
        ("BGA reball misalignment", ["BGA-256", "reball stencil"], False),
        ("Tombstone during rework", ["0402 caps", "hot tweezers"], False),
        ("Flux residue after rework", ["no-clean flux", "board surface"], False),
        ("Lifted trace", ["copper trace", "PCB pad"], False),
        ("Cold joint after rework", ["QFN-32", "hand solder"], False),
        ("Solder wicking to via", ["THT lead", "adjacent via"], False),
    ],
}

# Distinct, non-boilerplate symptom text for the ~10 demo-path faults. Each uses
# vocabulary specific to its failure mode so vector search can tell them apart
# (the generic template shared station boilerplate and blurred the reflow faults).
# ASCII only, to avoid terminal mojibake in the fallback demo.
DISTINCT_SYMPTOMS = {
    "RO-002": ("Small two-terminal chip passives lift and stand upright on one end "
               "during reflow, like miniature tombstones, when one pad wets and pulls "
               "the part before the other pad melts. Seen most on 0402 and 0201 chips "
               "near a thermal mass or board edge where heating is uneven."),
    "RO-001": ("The oven thermal profile has drifted outside the SAC305 window: peak "
               "temperature and time-above-liquidus no longer match the recipe, so joint "
               "formation is inconsistent from board to board and zone to zone."),
    "RO-003": ("Tiny spheres of solder scatter around the joints and across the board "
               "laminate after reflow, satellite balls flung off the paste deposit as "
               "trapped flux volatiles outgas too quickly during ramp."),
    "RO-004": ("Joints look dull, grainy and only partly coalesced, the solder never "
               "reached full liquidus or failed to wet, leaving weak high-resistance "
               "connections, typically over a large copper ground plane that sinks heat."),
    "RO-005": ("Fine-pitch joint surfaces look like a bunch of grapes, clusters of "
               "partially melted powder spheres that never merged into a smooth fillet, "
               "driven by paste oxidation and thin deposits on tiny apertures."),
    "RO-006": ("A BGA solder ball and the pad paste touch but never merge, an open that "
               "reads as closed until X-ray, the ball resting in a pillow of uncoalesced "
               "paste caused by dynamic package warpage and weak flux activity."),
    "SP-001": ("Unwanted solder shorts span adjacent pads, bridging fine-pitch QFN and "
               "QFP leads together right after paste printing, usually from excess paste "
               "volume, slump, or a misregistered stencil aperture."),
    "PP-001": ("The tape feeder stops advancing parts: a torn carrier tape or a component "
               "jammed in the sprocket halts the pick and throws a feed error on the "
               "placement machine, starving that slot."),
    "PP-002": ("The placement head cannot pick parts off the feeder, the nozzle loses "
               "vacuum on the component and drops or skips it during pickup, worst on "
               "tiny 0201 chips and thin QFN bodies."),
    "AOI-001": ("The automated optical inspector flags good solder joints as defective, "
                "a flood of false calls on one component type caused by lighting drift or "
                "a mismatched library model rather than any real quality escape."),
}


# fault_code -> (successes, attempts) for the 22 captured procedures.
SUCCESS_RATES = {
    "SP-001": (8, 8), "SP-002": (7, 9), "SP-003": (6, 7), "SP-004": (5, 9), "SP-005": (7, 8),
    "PP-001": (9, 10), "PP-002": (8, 8), "PP-003": (6, 9), "PP-004": (7, 10), "PP-005": (5, 6),
    "RO-001": (8, 9), "RO-002": (6, 8), "RO-003": (7, 7), "RO-004": (5, 9), "RO-005": (6, 10), "RO-006": (4, 9),
    "AOI-001": (9, 9), "AOI-002": (5, 8), "AOI-003": (7, 8),
    "SS-001": (6, 8), "SS-002": (7, 9), "SS-003": (5, 7),
}


# --------------------------------------------------------------------------- #
# Rich, hand-authored procedures for the marquee faults
# --------------------------------------------------------------------------- #
def _step(i, instruction, criteria=None, on_fail_goto=None):
    return {
        "index": i,
        "instruction": instruction,
        "decision_criteria": criteria,
        "on_fail_goto": on_fail_goto,
    }


RICH = {
    "SP-001": {  # Solder bridging
        "steps": [
            _step(0, "Pull the last 5 boards and inspect the bridged pads under 10x. Note whether bridges are on one side of the QFN or all around.",
                  "One-sided bridging => print offset. All-around => too much paste or slump.", on_fail_goto=None),
            _step(1, "Check stencil underside for paste buildup. Wipe with a lint-free wipe and IPA, run one understencil clean cycle.",
                  "If bridges clear after clean, root cause was understencil contamination — stop here.", on_fail_goto=3),
            _step(2, "Verify squeegee pressure is 6-8 kg and speed <= 25 mm/s. Reduce pressure 1 kg if paste is being pushed into apertures.",
                  "Bridges gone on next 3 boards => done.", on_fail_goto=3),
            _step(3, "ALTERNATE: reduce aperture size 10% via a step stencil or switch to the fine-pitch stencil (rev C). Re-run 5 boards.",
                  "This is the fix when pressure/clean don't hold. Confirm 5 clean boards before releasing the line.", on_fail_goto=None),
        ],
        "decision_criteria": "One-sided bridging points to registration; uniform bridging points to paste volume. Clean first, it's free.",
        "failure_branch": "If cleaning + pressure don't resolve it, the aperture is over-designed for the paste — step the stencil down (goto step 3).",
    },
    "SP-002": {  # Stencil aperture clogging
        "steps": [
            _step(0, "Check the understencil wipe frequency. Mei runs it every 5 prints on 0201 work; look at the counter.",
                  "Wipe interval > 8 prints on 0201 => that's your cause.", on_fail_goto=None),
            _step(1, "Run a solvent understencil clean cycle now and inspect 3 apertures under the scope for residual paste.",
                  "Apertures clear => reset wipe interval to 5 and resume.", on_fail_goto=2),
            _step(2, "ALTERNATE: paste is too cold / too old. Check paste temp is 22-25C and open time < 4h. Swap to a fresh jar, knead 30s.",
                  "If clogging returns within 20 boards after fresh paste, escalate to process eng — aperture aspect ratio may be < 0.66.", on_fail_goto=None),
        ],
        "decision_criteria": "Clogging on small apertures is almost always wipe interval or paste temperature before it's ever the stencil.",
        "failure_branch": "Fresh paste + correct wipe interval fails => aspect ratio problem, needs a redesigned stencil (goto step 2 then escalate).",
    },
    "PP-001": {  # Feeder jam
        "steps": [
            _step(0, "Read the feeder error on the NXT HMI. Note the slot number and whether it's a feed error or a pickup error.",
                  "Feed error => tape advance. Pickup error => go to the nozzle procedure instead.", on_fail_goto=None),
            _step(1, "Remove the feeder, open the cover, and check for a torn carrier tape or a component lodged in the sprocket.",
                  "Torn tape or jammed part visible => clear it, reload, re-teach pickup point.", on_fail_goto=3),
            _step(2, "Inspect the peel belt tension and the take-up reel. A slipping peel belt double-feeds and jams.",
                  "Peel belt slipping => replace belt, this feeder is done for the shift.", on_fail_goto=3),
            _step(3, "ALTERNATE: swap in a known-good feeder from the spares cart into the same slot and re-run 10 placements.",
                  "If the spare feeder runs clean, tag the original for maintenance. If it also jams, the slot rail is bent — move the job to another slot.", on_fail_goto=None),
        ],
        "decision_criteria": "Distinguish feed vs pickup first — half of 'feeder jams' are actually nozzle pickup failures.",
        "failure_branch": "If clearing the tape and checking the belt don't fix it, hot-swap the feeder (goto step 3); persistent = bent slot rail.",
    },
    "PP-002": {  # Nozzle pickup failure
        "steps": [
            _step(0, "Check which nozzle is failing and the part it's on. 0201 parts need nozzle 302, not 401.",
                  "Wrong nozzle size for the part => swap nozzle, re-teach. Right nozzle => continue.", on_fail_goto=None),
            _step(1, "Run the automatic nozzle clean + vacuum check. Watch the vacuum reading on pickup.",
                  "Vacuum below 60 kPa on pickup => vacuum path problem, go to alternate.", on_fail_goto=3),
            _step(2, "Inspect the nozzle tip rubber for wear or paste. Replace the tip if the rubber is glazed.",
                  "Fresh tip restores pickup => done, log the tip change.", on_fail_goto=3),
            _step(3, "ALTERNATE: check the vacuum line and filter back to the head. A clogged inline filter drops vacuum across all nozzles on that head.",
                  "If replacing the filter restores all nozzles, that was it. If only one nozzle is bad, the nozzle shaft seal is worn — pull the head for maintenance.", on_fail_goto=None),
        ],
        "decision_criteria": "Nozzle size vs part first, then vacuum reading. A low reading across the whole head is never the individual nozzle.",
        "failure_branch": "If nozzle swap + tip change don't fix it, chase the vacuum path/filter (goto step 3).",
    },
    "RO-001": {  # Reflow profile drift
        "steps": [
            _step(0, "Pull the last profile log. Compare peak temp and TAL (time above liquidus) against the SAC305 recipe window.",
                  "Peak < 235C or TAL < 45s => under-reflow drift. Peak > 250C => over-reflow.", on_fail_goto=None),
            _step(1, "Check for a failed or drifting thermocouple in the affected zone against the zone setpoint.",
                  "One zone reads >5C off its neighbors' trend => suspect that TC/heater.", on_fail_goto=3),
            _step(2, "Verify conveyor speed matches recipe. A 5% speed increase shortens TAL and mimics profile drift.",
                  "Speed corrected and next profile board passes => done.", on_fail_goto=3),
            _step(3, "ALTERNATE: run a profiling board (thermal profiler) through the oven and re-tune the drifting zone setpoint. Re-baseline the recipe.",
                  "If a single zone won't hold setpoint after re-tune, that heater/blower is failing — schedule maintenance and move production to the backup oven.", on_fail_goto=None),
        ],
        "decision_criteria": "Under vs over reflow from the log first. Speed and one bad TC explain most drift before a heater is actually dead.",
        "failure_branch": "If TC check + speed don't hold, profile the oven and re-tune (goto step 3); a zone that won't hold = failing heater.",
    },
    "RO-002": {  # Tombstoning (thermal)
        "steps": [
            _step(0, "Identify which parts tombstone — it's almost always 0402/0201 chips near a thermal mass or board edge.",
                  "Tombstones cluster near a ground plane or connector => uneven heating. Random => paste/placement.", on_fail_goto=None),
            _step(1, "Check the ramp rate in preheat. Too fast a ramp flashes flux on one end first and lifts the part.",
                  "Ramp > 2.5 C/s in preheat => slow it to 1.5-2.0 C/s and re-run.", on_fail_goto=3),
            _step(2, "Inspect paste deposits on the tombstoning footprints for imbalance (one pad more paste than the other).",
                  "Uneven paste => go fix the stencil/print at the printer, not the oven.", on_fail_goto=3),
            _step(3, "ALTERNATE: add a soak zone to even out the temperature across the board, or reduce the edge-zone top heat that's pulling one end.",
                  "If a soak + edge-heat trim doesn't stop it, the pad design is thermally unbalanced — flag for DFM, use hand-place touch-up meanwhile.", on_fail_goto=None),
        ],
        "decision_criteria": "Thermal tombstoning clusters spatially; paste-driven tombstoning is random. Location tells you the cause.",
        "failure_branch": "If ramp + paste checks fail, add a soak zone / trim edge heat (goto step 3); persistent = DFM pad imbalance.",
    },
    "RO-006": {  # Head-in-pillow
        "steps": [
            _step(0, "X-ray or dye-and-pry a suspect BGA. HiP shows the ball and pad paste as two touching-but-not-merged surfaces.",
                  "Confirmed HiP (ball/paste not coalesced) => continue. If it's a true open, different problem.", on_fail_goto=None),
            _step(1, "Check board warpage at reflow — HiP is dynamic warp separating ball from paste at peak.",
                  "Warpage-driven => go to the warp mitigation alternate.", on_fail_goto=3),
            _step(2, "Check paste/flux activity and TAL. Weak flux or short TAL fails to clean the ball oxide so it won't wet.",
                  "Extend TAL toward 60s and verify flux is in date; re-run and re-X-ray.", on_fail_goto=3),
            _step(3, "ALTERNATE: mitigate warp — add support/edge preheat, reduce peak delta across the package, or switch to a warp-tolerant profile. Consider paste-on-pad + dip flux for the BGA.",
                  "If profile + flux changes don't close it, the package is warping beyond spec — escalate to supplier/DFM; do not ship, quarantine the lot.", on_fail_goto=None),
        ],
        "decision_criteria": "HiP is oxide + dynamic warp. Confirm it's actually HiP by X-ray before you touch the profile.",
        "failure_branch": "If TAL/flux don't fix it, attack warpage (goto step 3); beyond-spec package warp => quarantine + escalate.",
    },
    "AOI-001": {  # AOI false call
        "steps": [
            _step(0, "Pull 20 recent calls for this component type and manually verify how many are real defects vs false.",
                  "False-call rate > 30% on one component => tuning issue, not a real quality drift.", on_fail_goto=None),
            _step(1, "Check whether lighting/threshold drifted — re-run the golden board and compare gray levels to the baseline.",
                  "Golden board fails too => it's calibration; recalibrate lighting and re-run.", on_fail_goto=3),
            _step(2, "Tighten the inspection window / adjust the threshold for that specific component library entry, not globally.",
                  "False calls drop and no escapes on the verify set => release.", on_fail_goto=3),
            _step(3, "ALTERNATE: the component library model is wrong for this board rev (e.g. shiny vs matte cap). Clone the library entry for rev C and re-teach from 10 good boards.",
                  "If a re-taught, rev-specific library still false-calls, the part finish varies lot-to-lot — widen tolerance and add to the manual verify list; loop QE in.", on_fail_goto=None),
        ],
        "decision_criteria": "Always confirm the false-call rate by hand before tuning — don't loosen thresholds and create escapes.",
        "failure_branch": "If recalibration + threshold don't fix it, re-teach a rev-specific library entry (goto step 3).",
    },
    "SS-001": {  # Selective solder bridging
        "steps": [
            _step(0, "Identify the bridged joints and the direction of travel over the nozzle. Bridges trail in the exit direction.",
                  "Bridges on the trailing side of pins => solder drainage/peel-off issue.", on_fail_goto=None),
            _step(1, "Check nozzle-to-board gap and solder wave height. Too high a wave floods adjacent pins.",
                  "Wave too high => lower to spec (typically 1-2 mm above nozzle) and re-run a board.", on_fail_goto=3),
            _step(2, "Verify preheat and flux. Insufficient flux on the exit side causes solder to bridge instead of peeling cleanly.",
                  "Increase flux coverage / preheat to spec and re-run.", on_fail_goto=3),
            _step(3, "ALTERNATE: reduce drag speed or add a small nitrogen boost / dwell at the exit to improve peel-off. Consider a different nozzle diameter for tight pin pitch.",
                  "If speed + flux + nitrogen don't clear tight-pitch bridging, the nozzle is too large for the pitch — swap to a smaller nozzle; if unavailable, route those joints to hand solder.", on_fail_goto=None),
        ],
        "decision_criteria": "Selective bridges are a peel-off problem: wave height, flux, and exit speed before you blame the program.",
        "failure_branch": "If wave height + flux don't fix it, tune exit speed / nitrogen or change nozzle size (goto step 3).",
    },
}


# --------------------------------------------------------------------------- #
# Parametric procedure for the remaining captured faults
# --------------------------------------------------------------------------- #
def build_generic_procedure(fault_name: str, station_name: str, components: list[str]):
    comp = components[0] if components else "the affected component"
    steps = [
        _step(0, f"Reproduce and characterize the '{fault_name}' at the {station_name}. "
                 f"Inspect the last 5 boards under magnification, focus on {comp}.",
              "If the defect is intermittent (< 1 in 5 boards), collect more samples before acting.", on_fail_goto=None),
        _step(1, f"Isolate the cause: check the machine parameters and consumables that most commonly drive '{fault_name}'.",
              "If one parameter is clearly out of its recipe window, that's your primary suspect.", on_fail_goto=3),
        _step(2, f"Apply the primary correction for '{fault_name}' (bring the out-of-window parameter back to spec) "
                 f"and run 5 verification boards.",
              "5 clean boards => root cause confirmed, release the line.", on_fail_goto=3),
        _step(3, f"ALTERNATE: the primary fix didn't hold. Swap the suspect consumable/module for {comp} "
                 f"with a known-good spare and re-run.",
              "If the swap fixes it, tag the original for maintenance. If not, escalate to process engineering with the sample boards.", on_fail_goto=None),
    ]
    return {
        "steps": steps,
        "decision_criteria": f"Characterize '{fault_name}' first, correct the out-of-window parameter, "
                             f"then swap the module if the parameter fix doesn't hold.",
        "failure_branch": f"If the parameter correction doesn't resolve '{fault_name}', hot-swap the suspect "
                          f"module/consumable (goto step 3) and escalate if that fails.",
    }


# --------------------------------------------------------------------------- #
# Build + insert
# --------------------------------------------------------------------------- #
def main():
    db = get_db()

    for name in ["stations", "fault_classes", "procedures", "fix_attempts",
                 "knowledge_gaps", "consent", "interview_sessions"]:
        db[name].delete_many({})

    # Stations
    station_docs = [{"_id": sid, "name": nm, "equipment_model": em} for sid, nm, em, _, _ in STATIONS]
    db.stations.insert_many(station_docs)

    fault_docs, procedure_docs, attempt_docs = [], [], []
    captured_count = 0

    for sid, sname, emodel, prefix, brev in STATIONS:
        for i, (fname, comps, captured) in enumerate(FAULTS[sid], start=1):
            fault_code = f"{prefix}-{i:03d}"
            symptom = DISTINCT_SYMPTOMS.get(fault_code) or \
                f"{fname} observed at the {sname} ({emodel}), affecting {', '.join(comps)}."
            fc_id = f"fc_{fault_code.lower().replace('-', '_')}"
            fault_docs.append({
                "_id": fc_id,
                "fault_code": fault_code,
                "name": fname,
                "station_id": sid,
                "station_name": sname,
                "equipment_model": emodel,
                "component_names": comps,
                "board_rev": brev,
                "symptom": symptom,
                "captured": captured,
            })

            if not captured:
                continue  # 38 coverage gaps stay uncaptured

            captured_count += 1
            detail = RICH.get(fault_code) or build_generic_procedure(fname, sname, comps)
            succ, att = SUCCESS_RATES[fault_code]
            proc_id = f"proc_{fault_code.lower().replace('-', '_')}"

            procedure_docs.append({
                "_id": proc_id,
                "fault_class_id": fc_id,
                "fault_code": fault_code,
                "fault_name": fname,
                "station_id": sid,
                "station_name": sname,
                "equipment_model": emodel,
                "component_names": comps,
                "board_rev": brev,
                "engineer": ENGINEER,
                "symptom": symptom,
                "symptom_embedding": embed(symptom, kind="document"),
                "steps": detail["steps"],
                "decision_criteria": detail["decision_criteria"],
                "failure_branch": detail["failure_branch"],
                # denormalized for fast ranking; fix_attempts remain source of truth
                "success_count": succ,
                "attempt_count": att,
                "created_at": NOW - timedelta(days=random.randint(20, 120)),
            })

            # fix_attempts history -> success_rate is derivable, recency varies
            outcomes = [True] * succ + [False] * (att - succ)
            random.shuffle(outcomes)
            for k, worked in enumerate(outcomes):
                attempt_docs.append({
                    "procedure_id": proc_id,
                    "fault_code": fault_code,
                    "station_id": sid,
                    "worked": worked,
                    "operator": random.choice(["op_a.chen", "op_m.rivera", "op_t.osei", "op_j.park"]),
                    "ts": NOW - timedelta(days=random.randint(0, 60), hours=random.randint(0, 23)),
                })

    db.fault_classes.insert_many(fault_docs)
    db.procedures.insert_many(procedure_docs)
    db.fix_attempts.insert_many(attempt_docs)

    # Consent + interview stub for Mei (interview agent owned by a teammate)
    db.consent.insert_one({
        "engineer": ENGINEER,
        "role": "Senior SMT Process Engineer",
        "granted": True,
        "scope": "Capture and deploy troubleshooting knowledge to line workstation agents.",
        "granted_at": NOW - timedelta(days=130),
    })
    db.interview_sessions.insert_one({
        "engineer": ENGINEER,
        "status": "completed",
        "captured_procedures": captured_count,
        "note": "STUB — interview agent is owned by a teammate.",
        "started_at": NOW - timedelta(days=130),
        "completed_at": NOW - timedelta(days=120),
    })

    total_faults = sum(len(v) for v in FAULTS.values())
    print("=" * 60)
    print("SEED COMPLETE")
    print(f"  embeddings          : {'Fireworks nomic-embed-text-v1.5' if using_real_embeddings() else 'deterministic offline (hashed)'}")
    print(f"  stations            : {len(station_docs)}")
    print(f"  fault_classes       : {total_faults}")
    print(f"  captured procedures : {captured_count}  (engineer: {ENGINEER})")
    print(f"  coverage gaps       : {total_faults - captured_count}")
    print(f"  fix_attempts        : {len(attempt_docs)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
