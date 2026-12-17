import copy

import numpy as np
import pytest

from taalmel_analysis.constants import IDX, JOINT_NAMES, NUM_LANDMARKS
from taalmel_analysis.geometry import joint_angles, mirror, normalize, resample, torso_length
from taalmel_analysis.pose_io import PoseFormatError, parse_pose, sequence_to_dict


def _figure(scale=1.0, shift=(0.0, 0.0)):
    from taalmel_analysis.synth import figure_landmarks, pose

    lm = figure_landmarks(pose(l_arm=90, l_elbow=90))
    return lm * scale + np.array(shift)


def test_joint_angle_known_values():
    xy = np.full((1, NUM_LANDMARKS, 2), np.nan)
    vis = np.ones((1, NUM_LANDMARKS))
    # Right angle at the left elbow: shoulder above, wrist to the side.
    xy[0, IDX["left_shoulder"]] = [0, 0]
    xy[0, IDX["left_elbow"]] = [0, 1]
    xy[0, IDX["left_wrist"]] = [1, 1]
    # Straight line at the right elbow.
    xy[0, IDX["right_shoulder"]] = [0, 0]
    xy[0, IDX["right_elbow"]] = [0, 1]
    xy[0, IDX["right_wrist"]] = [0, 2]
    ang, avis = joint_angles(xy, vis)
    assert ang[0, JOINT_NAMES.index("left_elbow")] == pytest.approx(90.0, abs=1e-6)
    assert ang[0, JOINT_NAMES.index("right_elbow")] == pytest.approx(180.0, abs=1e-6)
    # Knee landmarks are missing -> NaN, never a made-up value.
    assert np.isnan(ang[0, JOINT_NAMES.index("left_knee")])


def test_normalisation_removes_scale_and_position():
    a = _figure()[None]
    b = _figure(scale=2.7, shift=(300.0, -40.0))[None]
    na, nb = normalize(a), normalize(b)
    assert np.allclose(na, nb, atol=1e-9)
    assert torso_length(a) == pytest.approx(1.0, rel=1e-6)


def test_angles_identical_for_different_body_scales():
    v = np.ones((1, NUM_LANDMARKS))
    a1, _ = joint_angles(normalize(_figure()[None]), v)
    a2, _ = joint_angles(normalize(_figure(scale=0.4, shift=(5, 5))[None]), v)
    assert np.allclose(a1, a2, atol=1e-6)


def test_mirror_swaps_sides_and_flips_x():
    xy = normalize(_figure()[None])
    vis = np.ones((1, NUM_LANDMARKS))
    vis[0, IDX["left_wrist"]] = 0.2
    m, mv = mirror(xy, vis)
    assert m[0, IDX["right_wrist"], 0] == pytest.approx(-xy[0, IDX["left_wrist"], 0])
    assert mv[0, IDX["right_wrist"]] == pytest.approx(0.2)
    a, _ = joint_angles(xy, vis)
    b, _ = joint_angles(m, mv)
    # The raised LEFT arm becomes a raised RIGHT arm with the same angle.
    assert b[0, JOINT_NAMES.index("right_shoulder")] == pytest.approx(a[0, JOINT_NAMES.index("left_shoulder")])


def test_resample_keeps_gaps_missing():
    t = np.array([0.0, 0.1, 0.2, 1.0, 1.1])
    v = np.array([0.0, 1.0, 2.0, 10.0, 11.0])
    out = resample(t, v, np.array([0.05, 0.6, 1.05]), max_gap=0.25)
    assert out[0] == pytest.approx(0.5)
    assert np.isnan(out[1])          # inside a 0.8 s gap -> stays missing
    assert out[2] == pytest.approx(10.5)


def test_parse_pose_valid_and_roundtrip(reference):
    seq = parse_pose(reference)
    assert seq.xy.shape[1:] == (NUM_LANDMARKS, 2)
    again = parse_pose(sequence_to_dict(seq))
    assert np.allclose(np.nan_to_num(seq.xy), np.nan_to_num(again.xy), atol=0.5)


@pytest.mark.parametrize("mutate,message", [
    (lambda d: d.update(schema_version="v0"), "schema_version"),
    (lambda d: d.update(width=0), "width"),
    (lambda d: d["frames"].__setitem__(1, {"t": 0.0, "landmarks": None}), "increasing"),
    (lambda d: d["frames"][0].__setitem__("landmarks", [[0, 0, 0, 1]] * 5), "33"),
])
def test_parse_pose_rejects_bad_input(reference, mutate, message):
    bad = copy.deepcopy(reference)
    mutate(bad)
    with pytest.raises(PoseFormatError, match=message):
        parse_pose(bad)


def test_null_landmarks_become_invisible(reference):
    d = copy.deepcopy(reference)
    d["frames"][3]["landmarks"][IDX["left_wrist"]] = None
    d["frames"][4]["landmarks"] = None
    seq = parse_pose(d)
    assert np.isnan(seq.xy[3, IDX["left_wrist"]]).all()
    assert seq.vis[3, IDX["left_wrist"]] == 0.0
    assert np.isnan(seq.xy[4]).all()
