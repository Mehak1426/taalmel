"""Normalisation, mirroring, joint angles and resampling.

Why normalise? Two people filmed from different distances, or one tall and
one short dancer, should not look "wrong" just because their skeletons are a
different size or in a different spot. We move the hip centre to (0, 0) and
divide by the torso length, so only the *shape of the movement* is compared.
We never compare body size or shape between people.
"""
from __future__ import annotations

import numpy as np

from .constants import IDX, JOINTS, JOINT_NAMES, MIRROR_PAIRS


def hip_center(xy: np.ndarray) -> np.ndarray:
    """(T, 33, 2) -> (T, 2) midpoint of the two hips."""
    return (xy[:, IDX["left_hip"]] + xy[:, IDX["right_hip"]]) / 2.0


def torso_length(xy: np.ndarray) -> float:
    """Median distance between mid-shoulders and mid-hips over the clip.

    The median is robust to a few bad frames. Returns NaN if no frame has
    both shoulders and hips.
    """
    mid_sh = (xy[:, IDX["left_shoulder"]] + xy[:, IDX["right_shoulder"]]) / 2.0
    mid_hip = hip_center(xy)
    d = np.linalg.norm(mid_sh - mid_hip, axis=1)
    d = d[np.isfinite(d) & (d > 0)]
    return float(np.median(d)) if d.size else float("nan")


def normalize(xy: np.ndarray, scale: float | None = None) -> np.ndarray:
    """Translate each frame so the hip centre is at the origin and divide by
    the clip's torso length. Returns (T, 33, 2). NaNs stay NaN."""
    center = hip_center(xy)
    s = torso_length(xy) if scale is None else scale
    if not np.isfinite(s) or s <= 0:
        raise ValueError("cannot normalise: shoulders and hips were never visible together")
    return (xy - center[:, None, :]) / s


def mirror(xy: np.ndarray, vis: np.ndarray, center_x: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Mirror a pose left<->right.

    1. Flip x around ``center_x`` (default: 0, i.e. for normalised poses).
    2. Swap every left landmark with its right partner (so a raised right arm
       in the mirrored image is labelled as a raised left arm).
    """
    cx = 0.0 if center_x is None else center_x
    out = xy.copy()
    out[..., 0] = 2 * cx - out[..., 0]
    v = vis.copy()
    for a, b in MIRROR_PAIRS:
        out[:, [a, b]] = out[:, [b, a]]
        v[:, [a, b]] = v[:, [b, a]]
    return out, v


def joint_angles(xy: np.ndarray, vis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute the 10 joint angles per frame.

    Returns (angles, angle_vis), both (T, J) with J = len(JOINT_NAMES).
    angles are degrees in [0, 180]; NaN when a landmark is missing.
    angle_vis is the minimum visibility of the three landmarks involved.
    The angle is measured in the image plane (x, y). MediaPipe's z is too noisy
    from a single phone camera to help here.
    """
    T = xy.shape[0]
    angles = np.full((T, len(JOINT_NAMES)), np.nan)
    avis = np.zeros((T, len(JOINT_NAMES)))
    for j, name in enumerate(JOINT_NAMES):
        a, b, c = JOINTS[name]
        v1 = xy[:, a] - xy[:, b]
        v2 = xy[:, c] - xy[:, b]
        n1 = np.linalg.norm(v1, axis=1)
        n2 = np.linalg.norm(v2, axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            cosang = np.sum(v1 * v2, axis=1) / (n1 * n2)
        cosang = np.clip(cosang, -1.0, 1.0)
        ang = np.degrees(np.arccos(cosang))
        ang[(n1 == 0) | (n2 == 0)] = np.nan
        angles[:, j] = ang
        avis[:, j] = np.minimum(np.minimum(vis[:, a], vis[:, b]), vis[:, c])
    return angles, avis


def resample(times: np.ndarray, values: np.ndarray, new_times: np.ndarray, max_gap: float = 0.25) -> np.ndarray:
    """Linearly resample ``values`` (T, ...) from ``times`` onto ``new_times``.

    Works per column and respects NaN: a new sample is NaN if it falls outside
    the valid data or inside a gap longer than ``max_gap`` seconds. This keeps
    missing landmarks missing instead of inventing positions.
    """
    flat = values.reshape(values.shape[0], -1)
    out = np.full((len(new_times), flat.shape[1]), np.nan)
    for k in range(flat.shape[1]):
        col = flat[:, k]
        ok = np.isfinite(col)
        if ok.sum() < 2:
            continue
        tv, cv = times[ok], col[ok]
        res = np.interp(new_times, tv, cv, left=np.nan, right=np.nan)
        # Blank out samples that sit inside large gaps between valid points.
        idx = np.searchsorted(tv, new_times)
        idx = np.clip(idx, 1, len(tv) - 1)
        gap = tv[idx] - tv[idx - 1]
        res[gap > max_gap] = np.nan
        out[:, k] = res
    return out.reshape((len(new_times),) + values.shape[1:])


def mean_angle_distance(a: np.ndarray, b: np.ndarray, joints: list[int] | None = None) -> float:
    """Mean absolute difference (degrees) between two angle vectors, ignoring NaN."""
    if joints is not None:
        a, b = a[joints], b[joints]
    d = np.abs(a - b)
    d = d[np.isfinite(d)]
    return float(d.mean()) if d.size else float("nan")
