"""Shared constants for the TaalMel analysis engine.

Everything here is plain data so that the backend, the fixtures generator and
the tests all agree on the same numbers. If you change a threshold, update
docs/ANALYSIS_METHOD.md as well so the documentation stays honest.
"""

POSE_SCHEMA_VERSION = "taalmel.pose.v1"
ANALYSIS_SCHEMA_VERSION = "taalmel.analysis.v1"
ADAPTATION_SCHEMA_VERSION = "taalmel.adaptation.v1"
MOVE_SCHEMA_VERSION = "taalmel.move.v1"

NUM_LANDMARKS = 33

# MediaPipe Pose landmark names, in index order (0..32).
LANDMARK_NAMES = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer",
    "right_eye_inner", "right_eye", "right_eye_outer",
    "left_ear", "right_ear", "mouth_left", "mouth_right",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_pinky", "right_pinky",
    "left_index", "right_index", "left_thumb", "right_thumb",
    "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle", "left_heel", "right_heel",
    "left_foot_index", "right_foot_index",
]
IDX = {name: i for i, name in enumerate(LANDMARK_NAMES)}

# Left/right landmark pairs. Used to mirror a pose (swap sides + flip x).
MIRROR_PAIRS = [
    (1, 4), (2, 5), (3, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16),
    (17, 18), (19, 20), (21, 22), (23, 24), (25, 26), (27, 28), (29, 30),
    (31, 32),
]

# Joint angle = angle at the middle landmark of (a, b, c), in degrees (0..180).
# 180 means the three points are in a straight line.
JOINTS = {
    "left_shoulder": (IDX["left_hip"], IDX["left_shoulder"], IDX["left_elbow"]),
    "right_shoulder": (IDX["right_hip"], IDX["right_shoulder"], IDX["right_elbow"]),
    "left_elbow": (IDX["left_shoulder"], IDX["left_elbow"], IDX["left_wrist"]),
    "right_elbow": (IDX["right_shoulder"], IDX["right_elbow"], IDX["right_wrist"]),
    "left_hip": (IDX["left_shoulder"], IDX["left_hip"], IDX["left_knee"]),
    "right_hip": (IDX["right_shoulder"], IDX["right_hip"], IDX["right_knee"]),
    "left_knee": (IDX["left_hip"], IDX["left_knee"], IDX["left_ankle"]),
    "right_knee": (IDX["right_hip"], IDX["right_knee"], IDX["right_ankle"]),
    "left_ankle": (IDX["left_knee"], IDX["left_ankle"], IDX["left_foot_index"]),
    "right_ankle": (IDX["right_knee"], IDX["right_ankle"], IDX["right_foot_index"]),
}
JOINT_NAMES = list(JOINTS.keys())

# Ankle angles from a front-facing phone camera are noisy, so they count half
# as much in the posture score and only produce feedback for very large errors.
JOINT_WEIGHTS = {name: (0.5 if "ankle" in name else 1.0) for name in JOINT_NAMES}

# Joints whose visibility decides the "low confidence" rule (ankles excluded).
REQUIRED_JOINTS = [j for j in JOINT_NAMES if "ankle" not in j]

# Wrists and ankles drive the timing signal (they move most on each count).
TIMING_LANDMARKS = [IDX["left_wrist"], IDX["right_wrist"], IDX["left_ankle"], IDX["right_ankle"]]


def mirror_joint_name(name: str) -> str:
    """left_elbow -> right_elbow and vice versa."""
    if name.startswith("left_"):
        return "right_" + name[len("left_"):]
    if name.startswith("right_"):
        return "left_" + name[len("right_"):]
    return name


# ---------------------------------------------------------------------------
# Engineering defaults. These are starting values, NOT validated accuracy
# figures. Calibrate them on your own consented test clips (see
# docs/VALIDATION_PROCEDURE.md) and record what you changed and why.
# ---------------------------------------------------------------------------
DEFAULT_PARAMS = {
    # A landmark counts as "visible" at or above this MediaPipe visibility.
    "visibility_threshold": 0.5,
    # If fewer than this fraction of required joint observations in a count
    # are visible, the count is reported as low confidence (no score).
    "min_visible_fraction": 0.6,
    # Uniform sampling rate used internally for comparison (frames/second).
    "analysis_fps": 15.0,
    # Posture score = 100 * max(0, 1 - mean_error / posture_error_scale_deg).
    "posture_error_scale_deg": 60.0,
    # A joint is reported as a mistake when its mean error in a count is at
    # least this many degrees (ankles use ankle_issue_threshold_deg).
    "issue_threshold_deg": 25.0,
    "ankle_issue_threshold_deg": 35.0,
    # DTW may shift posture frames by at most this fraction of a beat.
    "dtw_band_beats": 0.5,
    # Timing: search for the learner's movement within +/- this many beats.
    "timing_search_beats": 0.75,
    # Timing: correlation window around each count (beats on each side).
    "timing_context_beats": 2.0,
    # |lag| <= this fraction of a beat is "on time".
    "on_time_fraction": 0.15,
    # Minimum normalised correlation to trust a timing measurement.
    "min_timing_correlation": 0.5,
    # Mirror decision: the mirrored comparison must beat the normal one by
    # this factor AND by at least mirror_min_difference_deg.
    "mirror_ratio": 0.8,
    "mirror_min_difference_deg": 2.0,
    # Overall score weights (used only when both parts are available).
    "posture_weight": 0.7,
    "timing_weight": 0.3,
}

BPM_MIN = 40.0
BPM_MAX = 240.0
