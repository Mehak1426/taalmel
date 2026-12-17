import copy

import numpy as np
import pytest

from taalmel_analysis.adapt import (AdaptationInputError, fit_move, propose_adaptation, segment_window,
                                    splice_reference)
from taalmel_analysis.compare import analyze
from taalmel_analysis.library import LibraryError, angles_dict, parse_move
from taalmel_analysis.pose_io import parse_pose


# ---------------- library ----------------
def test_library_loads_and_is_well_formed(library):
    assert 5 <= len(library) <= 8
    ids = [m.id for m in library]
    assert len(ids) == len(set(ids))
    for m in library:
        assert m.counts == 4
        assert m.data["provenance"]["license"]
        for lang in ("en", "hi"):
            assert len(m.data["coaching"][lang]) == m.counts, f"{m.id}: one coaching line per count ({lang})"
            assert m.data["name"][lang]


def test_stored_entry_exit_angles_match_recording(library):
    for m in library:
        for key, arr in (("entry_pose_angles_deg", m.entry_angles), ("exit_pose_angles_deg", m.exit_angles)):
            stored = m.data[key]
            fresh = angles_dict(arr)
            for joint, v in fresh.items():
                if v is not None:
                    assert stored[joint] == pytest.approx(v, abs=0.5), f"{m.id} {key} {joint} is stale"


def test_bad_move_is_rejected(library):
    d = copy.deepcopy(library[0].data)
    d["beat_times_sec"] = d["beat_times_sec"][:3]
    with pytest.raises(LibraryError):
        parse_move(d)


# ---------------- adaptation ----------------
@pytest.fixture(scope="module")
def proposal(reference, results, library):
    return propose_adaptation(reference, results["rehearsal_correct"], 17, 20, library)


def test_turn_section_is_detected_as_hard(proposal):
    f = proposal["segment"]["features"]
    assert f["has_turn"] is True
    assert f["difficulty_estimate"] >= 2


def test_candidates_are_easier_same_length_and_have_no_turn(proposal, library):
    by_id = {m.id: m for m in library}
    assert proposal["candidates"], proposal["no_match_reason"]
    for c in proposal["candidates"]:
        m = by_id[c["move_id"]]
        assert m.counts == 4
        assert m.data["has_turn"] is False
        assert m.difficulty < proposal["segment"]["features"]["difficulty_estimate"] or m.difficulty == 1
    rejected = {r["move_id"] for r in proposal["rejected"]}
    assert "half_turn_step" in rejected


def test_selected_move_fits_the_exact_duration(proposal):
    seg = proposal["segment"]
    assert proposal["selected"] is not None
    assert proposal["selected"]["fitted_duration_sec"] == pytest.approx(seg["end_sec"] - seg["start_sec"], abs=1e-3)
    pv = proposal["preview"]
    assert len(pv["original_frames"]) == len(pv["alternative_frames"])
    assert pv["alternative_frames"][-1]["t"] == pytest.approx(seg["end_sec"] - seg["start_sec"], abs=1e-3)
    assert proposal["selected"]["continuity"]["passes"] is True


def test_fit_move_hits_every_target_beat(library):
    m = next(x for x in library if x.id == "hip_bounce_hands")
    target = np.array([10.0, 10.5, 11.2, 11.8, 12.4])   # deliberately uneven beats
    times, xy, vis = fit_move(m, target, fps=30)
    assert times[0] == pytest.approx(10.0) and times[-1] == pytest.approx(12.4)
    # Knees are bent on move beat 1 and 3 (indices 1, 3): check the fitted
    # pose at target beat 1 matches the move at its own beat 1.
    from taalmel_analysis.geometry import joint_angles, resample
    fa, _ = joint_angles(xy, vis)
    ma, _ = joint_angles(m.norm_xy, m.seq.vis)
    k = list(times).index(min(times, key=lambda t: abs(t - 10.5)))
    want = resample(m.seq.times, ma, np.array([m.beat_times[1]]))[0]
    assert np.nanmax(np.abs(fa[k] - want)) < 6.0


def test_adaptation_is_deterministic(reference, results, library):
    a = propose_adaptation(reference, results["rehearsal_correct"], 17, 20, library, adaptation_id="x")
    b = propose_adaptation(reference, results["rehearsal_correct"], 17, 20, library, adaptation_id="x")
    a.pop("created_at"), b.pop("created_at")
    assert a == b


def test_section_length_with_no_matching_moves(reference, results, library):
    p = propose_adaptation(reference, results["rehearsal_correct"], 17, 19, library)
    assert p["selected"] is None
    assert "3 counts" in p["no_match_reason"]


@pytest.mark.parametrize("start,end", [(0, 4), (20, 17), (30, 40)])
def test_invalid_count_range(reference, results, library, start, end):
    with pytest.raises(AdaptationInputError):
        propose_adaptation(reference, results["rehearsal_correct"], start, end, library)


def test_segment_window_math():
    s, e, bt = segment_window([1.0, 1.6, 2.2, 2.8, 3.4, 4.0], 2, 4)
    assert (s, e) == (1.6, 3.4) and len(bt) == 4


# ---------------- splice + practise again ----------------
def test_splice_only_changes_the_section(reference, proposal, library):
    ref_before = copy.deepcopy(reference)
    spliced = splice_reference(reference, proposal, library)
    assert reference == ref_before, "the original reference must never be modified"
    a, b = parse_pose(reference), parse_pose(spliced)
    start, end = proposal["segment"]["start_sec"], proposal["segment"]["end_sec"]
    diff = np.nanmax(np.abs(np.nan_to_num(a.xy) - np.nan_to_num(b.xy)), axis=(1, 2))
    outside = (a.times < start - 0.2) | (a.times > end + 0.2)
    inside = (a.times > start + 0.2) & (a.times < end - 0.2)
    assert diff[outside].max() < 1e-6
    assert diff[inside].max() > 5.0
    assert spliced["source"] == "spliced-reference"


def test_practice_against_spliced_reference(reference, proposal, library, timing):
    from analysis_fixtures import load

    spliced = splice_reference(reference, proposal, library)
    practice = load("rehearsal_practice_alternative.pose.json")
    original_dancer = load("rehearsal_correct.pose.json")
    good = analyze(spliced, practice, timing)
    old = analyze(spliced, original_dancer, timing)
    sec = lambda r: [c["posture"]["score"] for c in r["counts"] if 18 <= c["count"] <= 20]
    # Doing the accepted alternative scores higher in that section than doing the old hard move.
    assert min(sec(good)) > max(sec(old))
    assert np.mean(sec(good)) >= 85


def test_stub_is_clearly_labelled():
    from taalmel_analysis import stub

    r = stub.analyze({}, {})
    assert r["is_stub"] is True
    assert r["source"]["is_sample_data"] is True
    assert "STUB" in r["warnings"][0]
