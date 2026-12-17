"""Behaviour tests for the comparison engine on synthetic fixtures with KNOWN
planted differences. These check the engine finds what we planted; they are
not a measure of real-world accuracy (see docs/VALIDATION_PROCEDURE.md)."""
import copy

import numpy as np
import pytest

from taalmel_analysis import synth as S
from taalmel_analysis.compare import analyze
from taalmel_analysis.constants import IDX


def _issue_counts(result, joint_substr):
    return {c["count"] for c in result["counts"]
            for i in c["issues"] if i["type"] == "posture" and joint_substr in i["joint"]}


def test_result_shape(results):
    r = results["rehearsal_correct"]
    assert r["schema_version"] == "taalmel.analysis.v1"
    assert r["summary"]["counts_total"] == 32
    c = r["counts"][0]
    for key in ("count", "ref_start_sec", "rehearsal_start_sec", "confidence", "posture", "timing", "issues"):
        assert key in c
    assert r["counts"][0]["rehearsal_start_sec"] == pytest.approx(r["counts"][0]["ref_start_sec"] + 0.4, abs=1e-3)


def test_identical_sequences_score_near_perfect(reference):
    timing = {"bpm": 100, "first_beat_sec": 1.0, "rehearsal_offset_sec": 0.0}
    r = analyze(reference, reference, timing)
    assert r["summary"]["posture_score"] > 99
    assert r["summary"]["timing_score"] > 95
    assert r["summary"]["counts_with_issues"] == 0
    assert r["mirror"]["detected"] is False


def test_correct_rehearsal_scores_high(results):
    s = results["rehearsal_correct"]["summary"]
    assert s["posture_score"] >= 85
    assert s["timing_score"] >= 85
    assert s["counts_with_issues"] <= 2


def test_half_beat_late_is_a_timing_error_not_a_posture_error(results):
    r = results["rehearsal_late"]
    s = r["summary"]
    assert s["posture_score"] >= 85, "DTW should line up the shapes"
    late = s["timing_status_counts"]["late"]
    assert late >= 0.75 * s["counts_total"], "a half-beat delay must be reported as late"
    assert 220 <= s["median_lag_ms"] <= 380
    assert s["timing_score"] < 30


def test_wrong_arm_is_flagged_on_counts_9_to_12(results):
    flagged = _issue_counts(results["rehearsal_wrong_arm"], "shoulder")
    assert {9, 10, 11} <= flagged
    assert flagged <= {8, 9, 10, 11, 12, 13}, f"unexpected counts flagged: {flagged}"
    # Direction: the learner should raise the left arm more (and lower the right).
    issues = [i for c in results["rehearsal_wrong_arm"]["counts"] if c["count"] == 10 for i in c["issues"]]
    dirs = {(i["joint"], i["direction"]) for i in issues if i["type"] == "posture"}
    assert ("left_shoulder", "raise_arm_higher") in dirs


def test_mirrored_copy_is_detected_and_not_penalised(results):
    r = results["rehearsal_mirrored"]
    assert r["mirror"]["detected"] is True
    assert r["summary"]["posture_score"] >= 85
    assert r["summary"]["counts_with_issues"] <= 2


def test_mirrored_issue_uses_learners_own_side(reference, timing):
    kt = S.sample_key_times()
    reh = S.render([t + 0.4 for t in kt], S.sample_choreography(wrong_arm=True), 21.0,
                   S.RenderSettings(seed=3), mirror_image=True)
    r = analyze(reference, reh, timing)
    assert r["mirror"]["detected"] is True
    issues = [i for c in r["counts"] if c["count"] in (9, 10, 11) for i in c["issues"] if i["type"] == "posture"]
    assert issues, "the wrong-arm mistake must still be found in a mirrored performance"
    for i in issues:
        assert i["learner_joint"] != i["joint"], "mirrored learners get feedback about their own side"


def test_low_visibility_gives_low_confidence_not_a_score(results):
    counts = {c["count"]: c for c in results["rehearsal_low_visibility"]["counts"]}
    for n in (25, 26, 27, 28):
        assert counts[n]["low_confidence"] is True
        assert counts[n]["posture"]["score"] is None
        assert counts[n]["timing"]["score"] is None
    assert counts[10]["low_confidence"] is False


@pytest.mark.parametrize("fps", [10.0, 30.0])
def test_different_frame_rates(reference, timing, fps):
    kt = S.sample_key_times()
    reh = S.render([t + 0.4 for t in kt], S.sample_choreography(), 21.0, S.RenderSettings(fps=fps, seed=8))
    r = analyze(reference, reh, timing)
    assert r["summary"]["posture_score"] >= 85
    assert r["summary"]["timing_status_counts"]["on_time"] >= 28


def test_missing_offset_marks_timing_unavailable(reference, results):
    reh = _fixture("rehearsal_late.pose.json")
    r = analyze(reference, reh, {"bpm": 100, "first_beat_sec": 1.0})
    assert r["timing_basis"]["timing_available"] is False
    assert r["timing_basis"]["offset_method"] == "motion_estimate"
    assert r["summary"]["timing_score"] is None
    assert all(c["timing"]["status"] == "unavailable" for c in r["counts"])
    assert r["summary"]["posture_score"] is not None
    assert any("offset" in w.lower() for w in r["warnings"])


def test_no_beat_information_uses_segments_and_says_so(reference):
    reh = _fixture("rehearsal_correct.pose.json")
    r = analyze(reference, reh, None)
    assert r["timing_basis"]["method"] == "unavailable"
    assert r["timing_basis"]["reason"]
    assert r["summary"]["timing_score"] is None


@pytest.mark.parametrize("bad_bpm", [0, -5, 1000, "abc"])
def test_invalid_bpm_does_not_invent_timing(reference, bad_bpm):
    reh = _fixture("rehearsal_correct.pose.json")
    r = analyze(reference, reh, {"bpm": bad_bpm, "first_beat_sec": 1.0, "rehearsal_offset_sec": 0.4})
    assert r["timing_basis"]["method"] == "unavailable"
    assert r["summary"]["timing_score"] is None
    assert any("BPM" in w for w in r["warnings"])


def test_completely_hidden_rehearsal(reference, timing):
    reh = copy.deepcopy(_fixture("rehearsal_correct.pose.json"))
    for fr in reh["frames"]:
        for lm in fr["landmarks"]:
            lm[3] = 0.05
    r = analyze(reference, reh, timing)
    assert r["summary"]["posture_score"] is None
    assert r["summary"]["counts_low_confidence"] == r["summary"]["counts_total"]


def test_results_are_deterministic(reference, timing):
    reh = _fixture("rehearsal_wrong_arm.pose.json")
    a = analyze(reference, reh, timing)
    b = analyze(reference, reh, timing)
    a.pop("created_at"), b.pop("created_at")
    assert a == b


def _fixture(name):
    from analysis_fixtures import load

    return load(name)
