"""Adaptive choreography: replace a hard section with a simpler move that
fits the same counts.

Pipeline (each step is a small function so it can be tested on its own):

1. ``segment_window``     counts -> start/end seconds on the reference timeline
2. ``segment_features``   how hard is the flagged section? (speed, turn, focus)
3. ``rank_candidates``    filter the library (same count length, easier, no
                          turn) and rank by how smoothly each move starts and
                          ends compared with the dance around it
4. ``fit_move``           stretch/squeeze the chosen move onto the section's
                          beat times (piecewise linear between beats)
5. ``continuity``         check the entry/exit poses are close enough
6. ``splice_reference``   (repeat practice) a copy of the reference with the
                          section replaced, for the "practise again" job

Everything is deterministic: same input -> same answer, and every choice comes
with plain-language reasons. Amazon Bedrock only *explains* the result later;
it never chooses moves or invents coordinates.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import numpy as np

from .constants import ADAPTATION_SCHEMA_VERSION, IDX, JOINT_NAMES, REQUIRED_JOINTS, TIMING_LANDMARKS
from .geometry import hip_center, joint_angles, mean_angle_distance, normalize, resample, torso_length
from .library import Move, angles_dict
from .pose_io import PoseSequence, parse_pose, sequence_to_dict

REQ = [JOINT_NAMES.index(j) for j in REQUIRED_JOINTS]
# Thresholds (engineering defaults; see docs/ANALYSIS_METHOD.md).
TURN_WIDTH_RATIO = 0.55        # shoulders narrower than 55% of usual width -> turning
FAST_ARMS = 2.2                # torso lengths per second
FAST_LEGS = 0.7
MAX_CONTINUITY_DEG = 45.0      # entry/exit pose distance that still looks smooth
BLEND_SEC = 0.12               # cross-fade at the splice boundaries


class AdaptationInputError(ValueError):
    pass


def segment_window(beat_times: list[float], start_count: int, end_count: int) -> tuple[float, float, np.ndarray]:
    n = len(beat_times) - 1
    if not (1 <= start_count <= end_count <= n):
        raise AdaptationInputError(f"counts must be within 1..{n} and start <= end")
    bt = np.asarray(beat_times[start_count - 1:end_count + 1], dtype=float)
    return float(bt[0]), float(bt[-1]), bt


def segment_features(seq: PoseSequence, norm_xy: np.ndarray, start: float, end: float,
                     visibility_threshold: float = 0.5) -> dict:
    sel = (seq.times >= start) & (seq.times <= end)
    if sel.sum() < 3:
        raise AdaptationInputError("the reference has too few frames in this section")
    t = seq.times[sel]
    pts = norm_xy[sel][:, TIMING_LANDMARKS, :]
    vel = np.gradient(pts, t, axis=0)
    spd = np.linalg.norm(vel, axis=2)
    ok = seq.vis[sel][:, TIMING_LANDMARKS] >= visibility_threshold
    spd = np.where(ok, spd, np.nan)
    arm_speed = float(np.nanmean(spd[:, :2]))
    leg_speed = float(np.nanmean(spd[:, 2:]))
    width = np.abs(norm_xy[:, IDX["left_shoulder"], 0] - norm_xy[:, IDX["right_shoulder"], 0])
    usual = float(np.nanmedian(width))
    seg_min = float(np.nanmin(width[sel])) if np.isfinite(width[sel]).any() else usual
    has_turn = usual > 0 and seg_min < TURN_WIDTH_RATIO * usual
    score = int(has_turn) + int(arm_speed > FAST_ARMS) + int(leg_speed > FAST_LEGS)
    difficulty = 1 + min(2, score)
    focus = "upper" if leg_speed < 0.35 * max(arm_speed, 1e-6) else "full"
    reasons = []
    if has_turn:
        reasons.append("contains a turn")
    if leg_speed > FAST_LEGS:
        reasons.append("fast footwork")
    if arm_speed > FAST_ARMS:
        reasons.append("fast arm movement")
    return {
        "difficulty_estimate": difficulty,
        "has_turn": bool(has_turn),
        "focus": focus,
        "arm_speed": round(arm_speed, 2),
        "leg_speed": round(leg_speed, 2),
        "reasons": reasons,
    }


def _angles_at(seq: PoseSequence, norm_xy: np.ndarray, t: float) -> np.ndarray:
    ang, _ = joint_angles(norm_xy, seq.vis)
    return resample(seq.times, ang, np.array([t]))[0]


def rank_candidates(moves: list[Move], n_counts: int, features: dict, entry_angles: np.ndarray,
                    exit_angles: np.ndarray, max_difficulty: int | None = None) -> tuple[list[dict], list[dict]]:
    """Return (ranked_candidates, rejected). Lower score = better."""
    target = max_difficulty if max_difficulty is not None else max(1, features["difficulty_estimate"] - 1)
    ranked, rejected = [], []
    for m in moves:
        why_not = []
        if m.counts != n_counts:
            why_not.append(f"is {m.counts} counts long, the section is {n_counts}")
        if m.difficulty > target:
            why_not.append(f"difficulty {m.difficulty} is above the target {target}")
        if m.data["has_turn"]:
            why_not.append("contains a turn")
        if why_not:
            rejected.append({"move_id": m.id, "reasons": why_not})
            continue
        entry_d = mean_angle_distance(m.entry_angles, entry_angles, REQ)
        exit_d = mean_angle_distance(m.exit_angles, exit_angles, REQ)
        focus_match = m.data["focus"] == features["focus"]
        score = entry_d + exit_d + 8.0 * m.difficulty - (5.0 if focus_match else 0.0)
        reasons = [f"same length ({n_counts} counts)", f"difficulty {m.difficulty} (section ≈ {features['difficulty_estimate']})",
                   "no turn"]
        if focus_match:
            reasons.append(f"same body focus ({m.data['focus']})")
        ranked.append({
            "move_id": m.id, "name": m.data["name"], "difficulty": m.difficulty, "focus": m.data["focus"],
            "score": round(score, 2), "entry_distance_deg": round(entry_d, 1),
            "exit_distance_deg": round(exit_d, 1), "reasons": reasons,
        })
    ranked.sort(key=lambda c: (c["score"], c["move_id"]))
    return ranked, rejected


def fit_move(move: Move, target_beats: np.ndarray, fps: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Time-warp the move onto ``target_beats`` (piecewise linear between beats).

    Returns (times, norm_xy (T,33,2), vis (T,33)) on the target timeline.
    """
    times = np.arange(target_beats[0], target_beats[-1] + 1e-9, 1.0 / fps)
    if times[-1] < target_beats[-1] - 1e-6:
        times = np.append(times, target_beats[-1])
    move_t = np.interp(times, target_beats, move.beat_times)
    xy = resample(move.seq.times, move.norm_xy, move_t, max_gap=1.0)
    vis = np.nan_to_num(resample(move.seq.times, move.seq.vis, move_t, max_gap=1.0), nan=0.0)
    return times, xy, vis


def continuity(entry_ref: np.ndarray, exit_ref: np.ndarray, fitted_xy: np.ndarray, fitted_vis: np.ndarray) -> dict:
    ang, _ = joint_angles(fitted_xy, fitted_vis)
    e = mean_angle_distance(ang[0], entry_ref, REQ)
    x = mean_angle_distance(ang[-1], exit_ref, REQ)
    return {"entry_distance_deg": round(e, 1), "exit_distance_deg": round(x, 1),
            "max_allowed_deg": MAX_CONTINUITY_DEG,
            "passes": bool(e <= MAX_CONTINUITY_DEG and x <= MAX_CONTINUITY_DEG)}


def _frames_2d(xy: np.ndarray, vis: np.ndarray, times: np.ndarray, t0: float) -> list[dict]:
    out = []
    for i, t in enumerate(times):
        lms = []
        for j in range(xy.shape[1]):
            x, y = xy[i, j]
            lms.append(None if not (np.isfinite(x) and np.isfinite(y)) else
                       [round(float(x), 3), round(float(y), 3), round(float(vis[i, j]), 2)])
        out.append({"t": round(float(t - t0), 3), "landmarks": lms})
    return out


def propose_adaptation(reference, analysis: dict, start_count: int, end_count: int, moves: list[Move],
                       max_difficulty: int | None = None, fps: float = 15.0,
                       session_id: str | None = None, adaptation_id: str | None = None) -> dict:
    """Build an adaptation proposal (taalmel.adaptation.v1) for counts start..end."""
    seq = reference if isinstance(reference, PoseSequence) else parse_pose(reference)
    beats = analysis["timing_basis"]["beat_times_sec"]
    start, end, seg_beats = segment_window(beats, start_count, end_count)
    if start < seq.times[0] or end > seq.times[-1] + 1e-6:
        raise AdaptationInputError("the section is outside the reference recording")
    norm = normalize(seq.xy)
    feats = segment_features(seq, norm, start, end)
    entry_ref = _angles_at(seq, norm, start)
    exit_ref = _angles_at(seq, norm, end)
    n_counts = end_count - start_count + 1
    ranked, rejected = rank_candidates(moves, n_counts, feats, entry_ref, exit_ref, max_difficulty)

    result = {
        "schema_version": ADAPTATION_SCHEMA_VERSION,
        "adaptation_id": adaptation_id or uuid.uuid4().hex,
        "session_id": session_id,
        "job_id": analysis.get("job_id"),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "proposed",
        "segment": {
            "start_count": start_count, "end_count": end_count, "counts": n_counts,
            "start_sec": round(start, 3), "end_sec": round(end, 3),
            "beat_times_sec": [round(float(b), 3) for b in seg_beats],
            "features": feats,
        },
        "candidates": ranked[:3],
        "rejected": rejected,
        "selected": None,
        "preview": None,
        "no_match_reason": None,
        "is_sample_data": bool(analysis.get("source", {}).get("is_sample_data", False)),
    }
    if not ranked:
        result["no_match_reason"] = ("No move in the library is both shorter-or-equal in difficulty and "
                                     f"{n_counts} counts long. Try a 4-count section or add moves to the library.")
        return result

    # Prefer the best-ranked move whose transitions pass the continuity check.
    chosen, cont, fitted = None, None, None
    for cand in ranked:
        move = next(m for m in moves if m.id == cand["move_id"])
        times, fxy, fvis = fit_move(move, seg_beats, fps)
        c = continuity(entry_ref, exit_ref, fxy, fvis)
        if c["passes"]:
            chosen, cont, fitted = move, c, (times, fxy, fvis)
            break
    if chosen is None:
        result["no_match_reason"] = ("Every candidate starts or ends in a pose too different from the "
                                     "surrounding dance, so the switch would look abrupt.")
        return result

    times, fxy, fvis = fitted
    orig_xy = resample(seq.times, norm, times)
    orig_vis = np.nan_to_num(resample(seq.times, seq.vis, times), nan=0.0)
    result["selected"] = {
        "move_id": chosen.id,
        "name": chosen.data["name"],
        "difficulty": chosen.difficulty,
        "focus": chosen.data["focus"],
        "description": chosen.data.get("description", {}),
        "coaching": chosen.data["coaching"],
        "provenance": chosen.data["provenance"],
        "continuity": cont,
        "fitted_duration_sec": round(float(times[-1] - times[0]), 3),
        "entry_pose_angles_deg": angles_dict(chosen.entry_angles),
        "exit_pose_angles_deg": angles_dict(chosen.exit_angles),
    }
    result["preview"] = {
        "fps": fps,
        "coordinate_space": "torso-normalised (hip centre at 0,0; torso length = 1; y points down)",
        "beat_times_sec": [round(float(b - start), 3) for b in seg_beats],
        "original_frames": _frames_2d(orig_xy, orig_vis, times, start),
        "alternative_frames": _frames_2d(fxy, fvis, times, start),
    }
    return result


def splice_reference(reference, adaptation: dict, moves: list[Move], fps: float = 15.0) -> dict:
    """Return a NEW reference pose dict with the accepted move spliced in.

    The original reference is never modified. Positions are scaled back into
    the reference video's pixel space using the reference dancer's own hip
    position and torso length, and the boundaries are cross-faded for
    BLEND_SEC seconds.
    """
    if not adaptation.get("selected"):
        raise AdaptationInputError("this adaptation has no selected move")
    seq = reference if isinstance(reference, PoseSequence) else parse_pose(reference)
    move = next((m for m in moves if m.id == adaptation["selected"]["move_id"]), None)
    if move is None:
        raise AdaptationInputError(f"move {adaptation['selected']['move_id']} is not in the library")
    seg_beats = np.asarray(adaptation["segment"]["beat_times_sec"], dtype=float)
    start, end = float(seg_beats[0]), float(seg_beats[-1])
    _, fxy_grid, fvis_grid = fit_move(move, seg_beats, fps * 2)
    t_grid = np.linspace(start, end, fxy_grid.shape[0])
    scale = torso_length(seq.xy)
    centers = hip_center(seq.xy)

    new_xy = seq.xy.copy()
    new_vis = seq.vis.copy()
    for i, t in enumerate(seq.times):
        if t < start - BLEND_SEC or t > end + BLEND_SEC:
            continue
        tc = min(max(t, start), end)
        f_xy = resample(t_grid, fxy_grid, np.array([tc]), max_gap=1.0)[0]
        f_vis = resample(t_grid, fvis_grid, np.array([tc]), max_gap=1.0)[0]
        target = centers[i] + f_xy * scale
        if t < start:
            w = 1.0 - (start - t) / BLEND_SEC
        elif t > end:
            w = 1.0 - (t - end) / BLEND_SEC
        else:
            w = 1.0
        ok = np.isfinite(target).all(axis=1) & np.isfinite(new_xy[i]).all(axis=1)
        new_xy[i][ok] = (1 - w) * new_xy[i][ok] + w * target[ok]
        new_vis[i][ok] = np.minimum(new_vis[i][ok], np.nan_to_num(f_vis[ok], nan=0.0)) if w < 1 else np.nan_to_num(f_vis[ok], nan=0.0)
    spliced = PoseSequence(times=seq.times, xy=new_xy, vis=new_vis, width=seq.width, height=seq.height,
                           fps=seq.fps, source="spliced-reference", video_key=seq.video_key,
                           meta={"spliced_from": seq.source, "adaptation_id": adaptation["adaptation_id"],
                                 "move_id": move.id, "segment_sec": [start, end]})
    return sequence_to_dict(spliced)
