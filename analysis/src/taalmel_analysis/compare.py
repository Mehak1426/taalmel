"""Compare a rehearsal with a reference and produce the analysis result.

This is the main entry point of the analysis engine:

    from taalmel_analysis.compare import analyze
    result = analyze(reference_pose_dict, rehearsal_pose_dict, timing={...})

The result follows contracts/schemas/analysis.schema.json. Nothing in here
touches AWS, the network or the frontend, so it runs the same way on a laptop
and inside the Lambda worker.
"""
from __future__ import annotations

import math
import warnings
from datetime import datetime, timezone

import numpy as np

from . import beats as beats_mod
from .beats import TimingBasis, TimingInputError
from .constants import (ANALYSIS_SCHEMA_VERSION, DEFAULT_PARAMS, JOINT_NAMES, JOINT_WEIGHTS,
                        REQUIRED_JOINTS, mirror_joint_name)
from .dtw import banded_dtw, frame_cost_matrix
from .geometry import joint_angles, mirror, normalize, resample
from .pose_io import PoseSequence, parse_pose
from .timing import classify_lag, count_lags, motion_speed

DIRECTIONS = {
    "shoulder": ("raise_arm_higher", "lower_arm"),
    "elbow": ("straighten_arm", "bend_arm_more"),
    "hip": ("lift_leg_less", "lift_leg_higher"),
    "knee": ("straighten_knee", "bend_knee_more"),
    "ankle": ("check_foot", "check_foot"),
}


def _as_sequence(p) -> PoseSequence:
    return p if isinstance(p, PoseSequence) else parse_pose(p)


def _joint_group(name: str) -> str:
    return name.split("_", 1)[1]


def _round(x, nd=2):
    if x is None:
        return None
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return round(float(x), nd)


# ---------------------------------------------------------------------------
# Timing basis
# ---------------------------------------------------------------------------
def estimate_motion_offset(ref: PoseSequence, reh: PoseSequence, ref_norm, reh_norm, params,
                           max_offset_sec: float = 10.0) -> float:
    """Rough offset from movement alone. Used ONLY to line up posture when no
    music offset is known; it can absorb a real timing error, so timing is
    reported as unavailable whenever this estimate is used."""
    fps = params["analysis_fps"]
    g_ref = np.arange(ref.times[0], ref.times[-1], 1.0 / fps)
    g_reh = np.arange(reh.times[0], reh.times[-1], 1.0 / fps)
    a = motion_speed(ref.times, ref_norm, ref.vis, g_ref, params["visibility_threshold"])
    b = motion_speed(reh.times, reh_norm, reh.vis, g_reh, params["visibility_threshold"])
    a = (a - a.mean()) / (a.std() + 1e-9)
    b = (b - b.mean()) / (b.std() + 1e-9)
    best, best_val = 0, -np.inf
    max_lag = int(max_offset_sec * fps)
    for lag in range(-max_lag, max_lag + 1):
        x, y = (a, b[lag:]) if lag >= 0 else (a[-lag:], b)
        m = min(len(x), len(y))
        if m < 2 * fps:
            continue
        v = float(np.dot(x[:m], y[:m]) / m)
        if v > best_val:
            best_val, best = v, lag
    return best / fps + (reh.times[0] - ref.times[0])


def resolve_timing(ref: PoseSequence, reh: PoseSequence, ref_norm, reh_norm, timing: dict | None,
                   params: dict) -> TimingBasis:
    """Decide which beats/offset to use. Never invents a beat grid."""
    timing = timing or {}
    end = float(ref.times[-1])
    warnings_out: list[str] = []
    method, reason = "unavailable", None
    bpm = first = None
    beat_times = None

    if timing.get("beat_times_sec"):
        bt = np.asarray(timing["beat_times_sec"], dtype=float)
        bt = bt[(bt >= ref.times[0]) & (bt <= end)]
        if bt.size >= 2 and np.all(np.diff(bt) > 0):
            beat_times = bt
            method = timing.get("method", "audio")
            bpm = timing.get("bpm") or 60.0 / float(np.median(np.diff(bt)))
            first = float(bt[0])
        else:
            warnings_out.append("The supplied beat times were not usable.")
    if beat_times is None and timing.get("bpm") is not None:
        try:
            first = float(timing.get("first_beat_sec", 0.0) or 0.0)
            beat_times = beats_mod.grid_from_bpm(timing["bpm"], first, end)
            bpm = float(timing["bpm"])
            method = "manual"
        except TimingInputError as exc:
            reason = str(exc)
            warnings_out.append(f"Manual timing ignored: {exc}")
    if beat_times is None:
        beat_times = beats_mod.fixed_segments(end)
        method = "unavailable"
        reason = reason or "No beat information: the music could not be analysed and no BPM was given."
        warnings_out.append("Counts are 1-second segments because no beat information was available.")

    offset = timing.get("rehearsal_offset_sec")
    offset_method = None
    if offset is not None:
        try:
            offset = float(offset)
            offset_method = timing.get("offset_method") or ("audio" if method == "audio" else "manual")
        except (TypeError, ValueError):
            offset = None
            warnings_out.append("The rehearsal offset was not a number and was ignored.")
    if offset is None:
        offset = estimate_motion_offset(ref, reh, ref_norm, reh_norm, params)
        offset_method = "motion_estimate"
        reason = reason or ("The music offset between the two videos is unknown, so timing cannot be "
                            "measured fairly. Posture was lined up using movement only.")
        warnings_out.append("Timing is unavailable: no music offset between the two videos.")

    return TimingBasis(method=method, beat_times=beat_times, bpm=bpm, first_beat_sec=first,
                       rehearsal_offset_sec=offset, offset_method=offset_method, reason=reason,
                       warnings=warnings_out)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def analyze(reference, rehearsal, timing: dict | None = None, params: dict | None = None,
            job_id: str | None = None, session_id: str | None = None, kind: str = "analyze",
            is_sample_data: bool = False) -> dict:
    """Compare ``rehearsal`` against ``reference``.

    reference / rehearsal: pose dicts (taalmel.pose.v1) or PoseSequence.
    timing: optional dict with any of
        beat_times_sec (list, reference timeline), bpm, first_beat_sec,
        rehearsal_offset_sec, method ("audio"|"manual"), offset_method.
    """
    P = dict(DEFAULT_PARAMS)
    if params:
        P.update(params)
    ref = _as_sequence(reference)
    reh = _as_sequence(rehearsal)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return _analyze(ref, reh, timing, P, job_id, session_id, kind, is_sample_data)


def _analyze(ref, reh, timing, P, job_id, session_id, kind, is_sample_data) -> dict:
    vt = P["visibility_threshold"]
    ref_norm = normalize(ref.xy)
    reh_norm = normalize(reh.xy)
    basis = resolve_timing(ref, reh, ref_norm, reh_norm, timing, P)
    period = basis.beat_period
    offset = basis.rehearsal_offset_sec or 0.0
    fps = P["analysis_fps"]
    grid = np.arange(ref.times[0], ref.times[-1] + 1e-9, 1.0 / fps)

    # --- angles on a common grid (rehearsal shifted onto reference time) ---
    ref_ang, ref_avis = joint_angles(ref_norm, ref.vis)
    ref_a = resample(ref.times, ref_ang, grid)
    ref_v = np.nan_to_num(resample(ref.times, ref_avis, grid), nan=0.0)
    reh_t = reh.times - offset

    def reh_angles(mirrored: bool):
        xy, v = (mirror(reh_norm, reh.vis) if mirrored else (reh_norm, reh.vis))
        ang, avis = joint_angles(xy, v)
        return (resample(reh_t, ang, grid), np.nan_to_num(resample(reh_t, avis, grid), nan=0.0),
                xy, v)

    weights = np.array([JOINT_WEIGHTS[j] for j in JOINT_NAMES])
    band = max(1, int(math.ceil(P["dtw_band_beats"] * period * fps)))
    ref_ok = (ref_v >= vt) & np.isfinite(ref_a)

    candidates = {}
    for mirrored in (False, True):
        a, v, xy, vv = reh_angles(mirrored)
        ok = (v >= vt) & np.isfinite(a)
        cost = frame_cost_matrix(ref_a, a, ref_ok, ok, weights, band)
        path, mean_cost = banded_dtw(cost)
        candidates[mirrored] = dict(a=a, v=v, ok=ok, path=path, mean_cost=mean_cost, xy=xy, vis=vv)
    normal_err = candidates[False]["mean_cost"]
    mirror_err = candidates[True]["mean_cost"]
    use_mirror = (mirror_err < P["mirror_ratio"] * normal_err
                  and (normal_err - mirror_err) >= P["mirror_min_difference_deg"])
    chosen = candidates[use_mirror]

    # Map each reference grid frame to its matched rehearsal frames.
    matches: dict[int, list[int]] = {}
    for i, j in chosen["path"]:
        matches.setdefault(i, []).append(j)

    # --- timing signals (original timestamps, NOT DTW) ---
    ref_speed = motion_speed(ref.times, ref_norm, ref.vis, grid, vt)
    reh_xy, reh_vis = chosen["xy"], chosen["vis"]

    def reh_speed(shift_sec: float):
        return motion_speed(reh_t, reh_xy, reh_vis, grid + shift_sec, vt)

    windows = beats_mod.count_windows(basis.beat_times)
    if basis.timing_available:
        lags = count_lags(ref_speed, reh_speed, grid, windows, period, P["timing_search_beats"],
                          P["timing_context_beats"], P["min_timing_correlation"])
    else:
        lags = [{"lag_sec": None, "correlation": None, "ambiguous": False} for _ in windows]

    req_idx = [JOINT_NAMES.index(j) for j in REQUIRED_JOINTS]
    counts_out = []
    joint_err_acc = {j: [] for j in JOINT_NAMES}
    reh_start, reh_end = reh_t[0], reh_t[-1]
    for (num, start, end), lag in zip(windows, lags):
        frames = np.nonzero((grid >= start) & (grid < end))[0]
        pairs = [(i, j) for i in frames for j in matches.get(i, [])]
        covered = start >= reh_start - 1e-6 and end <= reh_end + 1e-6
        entry = {
            "count": num,
            "ref_start_sec": _round(start, 3), "ref_end_sec": _round(end, 3),
            "rehearsal_start_sec": _round(start + offset, 3), "rehearsal_end_sec": _round(end + offset, 3),
        }
        if not pairs or not covered:
            entry.update(confidence=0.0, low_confidence=True,
                         posture={"score": None, "mean_error_deg": None},
                         timing={"status": "unavailable", "lag_ms": None, "score": None, "correlation": None},
                         issues=[], note="The rehearsal does not cover this count.")
            counts_out.append(entry)
            continue
        pi = np.array([p[0] for p in pairs])
        pj = np.array([p[1] for p in pairs])
        both_ok = ref_ok[pi] & chosen["ok"][pj]                       # (n, J)
        confidence = float(both_ok[:, req_idx].mean())
        low = confidence < P["min_visible_fraction"]

        issues = []
        per_joint = {}
        if not low:
            diffs = chosen["a"][pj] - ref_a[pi]                       # signed, (n, J)
            num_w = den_w = 0.0
            for k, name in enumerate(JOINT_NAMES):
                okk = both_ok[:, k]
                if okk.sum() < 3:
                    continue
                d = diffs[okk, k]
                err = float(np.abs(d).mean())
                per_joint[name] = err
                joint_err_acc[name].append(err)
                num_w += JOINT_WEIGHTS[name] * err
                den_w += JOINT_WEIGHTS[name]
                thr = P["ankle_issue_threshold_deg"] if "ankle" in name else P["issue_threshold_deg"]
                if err >= thr:
                    group = _joint_group(name)
                    smaller, larger = DIRECTIONS[group]
                    signed = float(d.mean())
                    issues.append({
                        "type": "posture",
                        "joint": name,
                        "learner_joint": mirror_joint_name(name) if use_mirror else name,
                        "joint_group": group,
                        "ref_angle_deg": _round(float(np.nanmean(ref_a[pi[okk], k])), 1),
                        "rehearsal_angle_deg": _round(float(np.nanmean(chosen["a"][pj[okk], k])), 1),
                        "diff_deg": _round(err, 1),
                        "direction": smaller if signed < 0 else larger,
                    })
            mean_err = num_w / den_w if den_w else None
            score = None if mean_err is None else 100.0 * max(0.0, 1.0 - mean_err / P["posture_error_scale_deg"])
        else:
            mean_err = score = None
        issues.sort(key=lambda it: -it["diff_deg"])
        issues = issues[:2]  # at most two posture tips per count keeps feedback readable

        if low:
            t_status, t_score, lag_ms = "unavailable", None, None
        else:
            t_status, t_score = classify_lag(lag["lag_sec"], period, P["on_time_fraction"])
            lag_ms = None if lag["lag_sec"] is None else lag["lag_sec"] * 1000.0
        if t_status in ("early", "late"):
            issues.append({"type": "timing", "direction": t_status, "lag_ms": _round(lag_ms, 0)})

        entry.update(
            confidence=_round(confidence, 3), low_confidence=bool(low),
            posture={"score": _round(score, 1), "mean_error_deg": _round(mean_err, 1)},
            timing={"status": t_status, "lag_ms": _round(lag_ms, 0), "score": _round(t_score, 1),
                    "correlation": lag.get("correlation")},
            issues=issues,
        )
        counts_out.append(entry)

    posture_scores = [c["posture"]["score"] for c in counts_out if c["posture"]["score"] is not None]
    timing_scores = [c["timing"]["score"] for c in counts_out if c["timing"]["score"] is not None]
    posture_score = float(np.mean(posture_scores)) if posture_scores else None
    timing_score = float(np.mean(timing_scores)) if timing_scores else None
    if posture_score is not None and timing_score is not None:
        overall = P["posture_weight"] * posture_score + P["timing_weight"] * timing_score
    else:
        overall = posture_score if posture_score is not None else timing_score
    lags_ms = [c["timing"]["lag_ms"] for c in counts_out if c["timing"]["lag_ms"] is not None]
    status_counts = {s: sum(1 for c in counts_out if c["timing"]["status"] == s)
                     for s in ("on_time", "early", "late", "unavailable")}

    return {
        "schema_version": ANALYSIS_SCHEMA_VERSION,
        "job_id": job_id,
        "session_id": session_id,
        "kind": kind,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "reference_pose_source": ref.source,
            "rehearsal_pose_source": reh.source,
            "is_sample_data": bool(is_sample_data),
        },
        "timing_basis": basis.to_dict(),
        "mirror": {
            "detected": bool(use_mirror),
            "normal_error_deg": _round(normal_err, 1),
            "mirrored_error_deg": _round(mirror_err, 1),
        },
        "alignment": {"method": "dtw_band", "band_sec": _round(band / fps, 3), "analysis_fps": fps},
        "summary": {
            "posture_score": _round(posture_score, 1),
            "timing_score": _round(timing_score, 1),
            "overall_score": _round(overall, 1),
            "counts_total": len(counts_out),
            "counts_low_confidence": sum(1 for c in counts_out if c["low_confidence"]),
            "counts_with_issues": sum(1 for c in counts_out if c["issues"]),
            "timing_status_counts": status_counts,
            "median_lag_ms": _round(float(np.median(lags_ms)), 0) if lags_ms else None,
            "joint_mean_error_deg": {j: _round(float(np.mean(v)), 1) for j, v in joint_err_acc.items() if v},
        },
        "counts": counts_out,
        "parameters": {k: P[k] for k in sorted(P)},
        "warnings": basis.warnings,
    }
