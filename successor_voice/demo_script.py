"""The scripted demo. Fully deterministic so it runs with wifi OFF.

Record each engineer beat NOW, in a quiet room, to demo_recordings/<audio>.
Interviewer lines are pre-cached TTS. If a recording or cache entry is missing,
the runner falls back to text — the narrative still completes.
"""
RECORDINGS_DIR = "demo_recordings"

# Every interviewer line here gets pre-cached before the demo (no round trips).
DEMO_BEATS = [
    {"speaker": "interviewer",
     "text": "Someone on Reflow 2 asked about tombstoning on the 0402 caps "
             "Tuesday and I couldn't answer. Walk me through it — what's the "
             "first thing you check?"},
    {"speaker": "engineer", "audio": "eng_01.wav",
     "text": "First thing, I pull the reflow profile and look at the preheat "
             "ramp on the small parts."},
    {"speaker": "interviewer",
     "text": "Hold on — what exactly are you looking for in that ramp, and what "
             "tells you it is NOT the placement head?"},
    {"speaker": "engineer", "audio": "eng_02.wav",
     "text": "If the ramp is over about two and a half degrees a second on the "
             "0402s, one pad wets before the other and stands the part up. If the "
             "ramp is clean, it is not thermal — then I go check placement."},
    {"speaker": "interviewer",
     "text": "Good. And when fixing the ramp does not fix it?"},
    {"speaker": "engineer", "audio": "eng_03.wav",
     "text": "Then I look for a draft — uneven airflow across that zone. Usually "
             "a panel gap letting air in."},
    {"speaker": "interviewer",
     "text": "That is steps, decision criteria, and a failure branch. I have it — "
             "logging this one under Ray."},
]

# The procedure the scripted interview yields (pre-baked so capture needs no LLM).
CAPTURED_DOC = {
    "fault_class": "tombstoning",
    "title": "Tombstoning on 0402 chip caps",
    "equipment": "line-3 reflow oven",
    "steps": [
        {"order": 1, "action": "Pull the reflow profile, check preheat ramp on 0402s",
         "decision_criteria": "ramp over ~2.5 C/sec stands the small parts up"},
        {"order": 2, "action": "If ramp is clean, check placement",
         "decision_criteria": "clean ramp rules out thermal cause"},
    ],
    "decision_criteria": "only the 0402s tombstone, larger parts fine -> thermal, not placement",
    "branches": [{"condition": "if fixing the ramp doesn't fix it",
                  "then_action": "check for a draft / uneven airflow (panel gap)",
                  "leads_to": "airflow_imbalance"}],
    "source_engineer": "ray", "role": "engineer", "confidence": 0.86,
    "success_rate": "seven of eight times", "captured_at": "March 2024",
    "evidence_quote": "if the ramp is over two and a half a second, it stands the part up",
    "status": "deployable",
}

# The workstation question + answer for the deployment beat.
DEPLOY_QUESTION = "The 0402s are tombstoning on reflow 2, what do I check?"
DEPLOY_ANSWER = ("Start at the reflow profile — check the preheat ramp on the "
                 "small parts before you touch the placement head. Over about "
                 "two and a half a second and one pad wets first.")

INTERVIEWER_LINES = [b["text"] for b in DEMO_BEATS if b["speaker"] == "interviewer"]
