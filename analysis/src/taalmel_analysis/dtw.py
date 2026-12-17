"""Constrained Dynamic Time Warping (DTW) for POSTURE only.

DTW pairs each reference frame with the rehearsal frame that looks most
similar, allowing small speed differences. We limit how far it may shift
(a Sakoe-Chiba band of +/- half a beat by default) so it cannot "explain away"
big mistakes.

Important: DTW is never used for timing. Timing is measured separately on the
original timestamps (see timing.py), so a dancer who is half a beat late gets
a good posture score *and* a late timing result.
"""
from __future__ import annotations

import numpy as np

# Cost used for a frame pair where no joint is visible in both clips.
MISSING_COST_DEG = 60.0


def frame_cost_matrix(ref: np.ndarray, reh: np.ndarray, ref_ok: np.ndarray, reh_ok: np.ndarray,
                      weights: np.ndarray, band: int) -> np.ndarray:
    """Weighted mean absolute joint-angle difference for frame pairs in the band.

    ref, reh: (Tr, J) / (Th, J) angles in degrees.
    ref_ok, reh_ok: boolean masks of reliable (visible) angles.
    Returns (Tr, Th) with np.inf outside the band.
    """
    Tr, Th = ref.shape[0], reh.shape[0]
    cost = np.full((Tr, Th), np.inf)
    for i in range(Tr):
        lo, hi = max(0, i - band), min(Th, i + band + 1)
        if lo >= hi:
            continue
        d = np.abs(ref[i][None, :] - reh[lo:hi])               # (w, J)
        ok = ref_ok[i][None, :] & reh_ok[lo:hi]                 # (w, J)
        w = ok * weights[None, :]
        wsum = w.sum(axis=1)
        num = np.where(ok, d, 0.0) * weights[None, :]
        with np.errstate(invalid="ignore", divide="ignore"):
            c = num.sum(axis=1) / wsum
        c[wsum == 0] = MISSING_COST_DEG
        cost[i, lo:hi] = c
    return cost


def banded_dtw(cost: np.ndarray) -> tuple[list[tuple[int, int]], float]:
    """Classic DTW on a precomputed cost matrix (inf = forbidden).

    Returns (path, mean_cost_along_path). The path starts at (0, 0) and ends at
    (Tr-1, Th-1); if the band makes that impossible we fall back to the
    diagonal so the caller always gets a usable mapping.
    """
    Tr, Th = cost.shape
    acc = np.full((Tr + 1, Th + 1), np.inf)
    acc[0, 0] = 0.0
    for i in range(1, Tr + 1):
        row = cost[i - 1]
        js = np.nonzero(np.isfinite(row))[0]
        for j0 in js:
            j = j0 + 1
            best = min(acc[i - 1, j - 1], acc[i - 1, j], acc[i, j - 1])
            acc[i, j] = row[j0] + best
    if not np.isfinite(acc[Tr, Th]):
        n = min(Tr, Th)
        path = [(k, k) for k in range(n)]
        vals = [cost[k, k] for k in range(n) if np.isfinite(cost[k, k])]
        return path, float(np.mean(vals)) if vals else MISSING_COST_DEG
    # Backtrack.
    i, j = Tr, Th
    path = []
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        steps = [(acc[i - 1, j - 1], i - 1, j - 1), (acc[i - 1, j], i - 1, j), (acc[i, j - 1], i, j - 1)]
        _, i, j = min(steps, key=lambda s: s[0])
    path.reverse()
    vals = [cost[a, b] for a, b in path]
    return path, float(np.mean(vals))
