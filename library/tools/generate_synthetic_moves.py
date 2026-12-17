"""Generate the six ORIGINAL synthetic 4-count moves in library/moves/.

These are computer-generated stick-figure keyframes made for this project.
They let the adaptation feature work on day one. Replace or extend them with
the team's own consented recordings (see library/README.md).

Run from the repository root:
    python library/tools/generate_synthetic_moves.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis" / "src"))

from taalmel_analysis import synth as S  # noqa: E402
from taalmel_analysis.constants import MOVE_SCHEMA_VERSION  # noqa: E402
from taalmel_analysis.library import angles_dict, parse_move  # noqa: E402

BPM = 96.0
LEAD = 0.2           # seconds of still pose before the first beat
FPS = 15.0
PERIOD = 60.0 / BPM
BEATS = [round(LEAD + i * PERIOD, 4) for i in range(5)]

PROVENANCE = {
    "kind": "synthetic-original",
    "human_recording": False,
    "created_by": "library/tools/generate_synthetic_moves.py in the TaalMel repository",
    "license": "MIT (same licence as this repository)",
    "notes": "Computer-generated stick-figure keyframes. Not a recording of a person. "
             "Replace with the team's own consented recordings (library/README.md).",
}

P = S.pose
MOVES = [
    {
        "id": "side_step_clap", "difficulty": 1, "focus": "full", "has_turn": False, "movement_type": "step",
        "name": {"en": "Side step with clap", "hi": "साइड स्टेप और ताली"},
        "description": {
            "en": "A simple step left and right with claps. Stays on the spot, no turning.",
            "hi": "बाएँ और दाएँ एक आसान कदम, साथ में ताली। अपनी जगह पर, बिना घूमे।"},
        "coaching": {
            "en": ["Step your left foot out to the side and bring both hands together in front of your chest.",
                   "Step back to the middle and clap.",
                   "Step your right foot out to the side, hands at your chest.",
                   "Step back to the middle and clap."],
            "hi": ["बायाँ पैर बगल में रखें और दोनों हाथ सीने के सामने मिलाएँ।",
                   "बीच में वापस आएँ और ताली बजाएँ।",
                   "दायाँ पैर बगल में रखें, हाथ सीने के पास रखें।",
                   "बीच में वापस आएँ और ताली बजाएँ।"]},
        "keys": [P(l_arm=60, r_arm=60, l_elbow=90, r_elbow=90),
                 P(l_leg=20, l_arm=70, r_arm=70, l_elbow=100, r_elbow=100),
                 P(l_arm=60, r_arm=60, l_elbow=90, r_elbow=90),
                 P(r_leg=20, l_arm=70, r_arm=70, l_elbow=100, r_elbow=100),
                 P(l_arm=60, r_arm=60, l_elbow=90, r_elbow=90)],
    },
    {
        "id": "arm_wave_sway", "difficulty": 1, "focus": "upper", "has_turn": False, "movement_type": "arm",
        "name": {"en": "Arm wave with sway", "hi": "हाथ लहराना और झूमना"},
        "description": {
            "en": "Arms wave up one at a time while the body sways gently. Feet stay where they are.",
            "hi": "शरीर धीरे से झूमता है और हाथ बारी-बारी से ऊपर जाते हैं। पैर अपनी जगह पर रहते हैं।"},
        "coaching": {
            "en": ["Raise your left arm up and lean slightly to the left.",
                   "Swap: right arm up, lean slightly to the right.",
                   "Left arm up again, lean left.",
                   "Bring both arms down and stand tall."],
            "hi": ["बायाँ हाथ ऊपर उठाएँ और थोड़ा बाईं ओर झुकें।",
                   "बदलें: दायाँ हाथ ऊपर, थोड़ा दाईं ओर झुकें।",
                   "फिर से बायाँ हाथ ऊपर, बाईं ओर झुकें।",
                   "दोनों हाथ नीचे लाएँ और सीधे खड़े हों।"]},
        "keys": [P(l_arm=40, r_arm=40),
                 P(l_arm=140, r_arm=40, dx=0.05),
                 P(l_arm=40, r_arm=140, dx=-0.05),
                 P(l_arm=140, r_arm=40, dx=0.05),
                 P(l_arm=40, r_arm=40)],
    },
    {
        "id": "hip_bounce_hands", "difficulty": 1, "focus": "full", "has_turn": False, "movement_type": "bounce",
        "name": {"en": "Hands-on-hips bounce", "hi": "कमर पर हाथ रखकर उछाल"},
        "description": {
            "en": "A gentle knee bounce with hands on the hips. Good for catching the beat.",
            "hi": "कमर पर हाथ रखकर घुटनों से हल्का उछाल। ताल पकड़ने के लिए अच्छा।"},
        "coaching": {
            "en": ["Hands on your hips; bend both knees a little.", "Straighten your knees.",
                   "Bend your knees again.", "Straighten up."],
            "hi": ["हाथ कमर पर रखें; दोनों घुटने थोड़ा मोड़ें।", "घुटने सीधे करें।",
                   "फिर से घुटने मोड़ें।", "सीधे खड़े हो जाएँ।"]},
        "keys": [P(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110),
                 P(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110, l_knee=25, r_knee=25, dy=0.04),
                 P(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110),
                 P(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110, l_knee=25, r_knee=25, dy=0.04),
                 P(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110)],
    },
    {
        "id": "step_touch_point", "difficulty": 2, "focus": "full", "has_turn": False, "movement_type": "step",
        "name": {"en": "Step-touch with point", "hi": "स्टेप-टच और इशारा"},
        "description": {
            "en": "Step out and point up to the side, then back together. Medium difficulty.",
            "hi": "बाहर कदम रखें और ऊपर इशारा करें, फिर वापस साथ। मध्यम कठिनाई।"},
        "coaching": {
            "en": ["Step your left foot out and point your right arm up.", "Bring your feet together, arms down.",
                   "Step your right foot out and point your left arm up.", "Feet together, arms down."],
            "hi": ["बायाँ पैर बाहर रखें और दायाँ हाथ ऊपर की ओर इशारा करें।", "पैर साथ लाएँ, हाथ नीचे।",
                   "दायाँ पैर बाहर रखें और बायाँ हाथ ऊपर की ओर इशारा करें।", "पैर साथ, हाथ नीचे।"]},
        "keys": [P(), P(l_leg=20, r_arm=150), P(), P(r_leg=20, l_arm=150), P()],
    },
    {
        "id": "raised_arm_pump", "difficulty": 2, "focus": "upper", "has_turn": False, "movement_type": "arm",
        "name": {"en": "Raised-arm pump", "hi": "ऊपर हाथों से पंप"},
        "description": {
            "en": "Bhangra-style arm pumps above the head. Feet stay still.",
            "hi": "सिर के ऊपर भांगड़ा जैसे हाथों के पंप। पैर स्थिर रहते हैं।"},
        "coaching": {
            "en": ["Arms up with elbows bent.", "Push both arms straight up.", "Bend the elbows again.",
                   "Push straight up once more."],
            "hi": ["कोहनियाँ मोड़कर हाथ ऊपर रखें।", "दोनों हाथ सीधे ऊपर धकेलें।", "फिर से कोहनियाँ मोड़ें।",
                   "एक बार फिर सीधे ऊपर धकेलें।"]},
        "keys": [P(l_arm=150, r_arm=150, l_elbow=60, r_elbow=60), P(l_arm=170, r_arm=170, l_elbow=10, r_elbow=10),
                 P(l_arm=150, r_arm=150, l_elbow=60, r_elbow=60), P(l_arm=170, r_arm=170, l_elbow=10, r_elbow=10),
                 P(l_arm=150, r_arm=150, l_elbow=60, r_elbow=60)],
    },
    {
        "id": "half_turn_step", "difficulty": 2, "focus": "full", "has_turn": True, "movement_type": "turn",
        "name": {"en": "Half turn and back", "hi": "आधा घूमकर वापस"},
        "description": {
            "en": "A half turn and back. Kept in the library to show that the engine skips moves with turns.",
            "hi": "आधा घूमकर वापस आना। यह दिखाने के लिए है कि इंजन घूमने वाले स्टेप्स छोड़ देता है।"},
        "coaching": {
            "en": ["Step and start turning to your left.", "Finish the half turn.", "Turn back towards the front.",
                   "Face the front again."],
            "hi": ["कदम रखें और बाईं ओर घूमना शुरू करें।", "आधा घूमना पूरा करें।", "सामने की ओर वापस घूमें।",
                   "फिर से सामने की ओर मुँह करें।"]},
        "keys": [P(), P(turn=90, l_leg=20), P(turn=180), P(turn=90, r_leg=20), P()],
    },
]


def build(move: dict) -> dict:
    keys = move["keys"]
    key_times = [0.0] + BEATS + [BEATS[-1] + LEAD]
    keyframes = [keys[0]] + keys + [keys[-1]]
    pose_dict = S.render(key_times, keyframes, BEATS[-1] + LEAD, S.RenderSettings(fps=FPS, seed=7),
                         source="synthetic-fixture")
    data = {
        "schema_version": MOVE_SCHEMA_VERSION,
        "id": move["id"],
        "name": move["name"],
        "description": move["description"],
        "counts": 4,
        "bpm_recorded": BPM,
        "beat_times_sec": BEATS,
        "difficulty": move["difficulty"],
        "movement_type": move["movement_type"],
        "focus": move["focus"],
        "has_turn": move["has_turn"],
        "coaching": move["coaching"],
        "provenance": PROVENANCE,
        "pose": pose_dict,
    }
    m = parse_move(data)
    data["entry_pose_angles_deg"] = angles_dict(m.entry_angles)
    data["exit_pose_angles_deg"] = angles_dict(m.exit_angles)
    return data


def main() -> None:
    out_dir = ROOT / "library" / "moves"
    out_dir.mkdir(parents=True, exist_ok=True)
    for mv in MOVES:
        data = build(mv)
        path = out_dir / f"{mv['id']}.json"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
