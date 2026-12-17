"""Timing: is the learner early, late or on time on each count?

Method (kept deliberately simple so the team can explain it):

1. Build a "motion speed" signal for each clip: how fast the wrists and
   ankles move (in normalised body units per second), using the ORIGINAL
   timestamps. Hits, steps and arm swings show up as bumps in this signal.
2. Move the rehearsal onto the reference timeline using the music offset
   (from the audio, or typed in by the user). After this step, a perfectly
   timed dancer's bumps line up with the reference's bumps.
3. For each count, take a window of the reference signal (the count plus two
   beats of context on each side) and slide the rehearsal signal by up to
   +/- 0.75 beat. The shift with the best match is the *lag*.
   Positive lag = the learner moves LATER than the reference.
4. The context window makes the answer unambiguous even when moves repeat
   every beat; if the best match is weak we report "unavailable" for that
   count instead of guessing.
"""
from __future__ import annotations

import numpy as np

from .constants import TIMING_LANDMARKS


def motion_speed(times: np.ndarray, norm_xy: np.ndarray, vis: np.ndarray, grid: np.ndarray,
                 visibility_threshold: float) -> np.ndarray:
    """Visibility-weighted speed of wrists + ankles, sampled on ``grid``.

    norm_xy is (T, 33, 2) in torso units, so speeds are comparable between
    dancers of different sizes and camera distances.
    """
    from .geometry import resample

    pts = norm_xy[:, TIMING_LANDMARKS, :].copy()
    ok = vis[:, TIMING_LANDMARKS] >= visibility_threshold
    pts[~ok] = np.nan
    res = resample(times, pts, grid)                           # (G, 4, 2)
    dt = np.gradient(grid)
    vel = np.gradient(res, axis=0) / dt[:, None, None]
    speed = np.linalg.norm(vel, axis=2)                        # (G, 4)
    speed = np.nanmean(np.where(np.isfinite(speed), speed, np.nan), axis=1) if speed.size else speed
    speed = np.where(np.isfinite(speed), speed, 0.0)
    # Light smoothing (3-sample moving average) to reduce landmark jitter.
    kernel = np.ones(3) / 3.0
    return np.convolve(speed, kernel, mode="same")


def _ncc(x: np.ndarray, y: np.ndarray) -> float:
    """Normalised cross-correlation of two equal-length windows (-1..1)."""
    x = x - x.mean()
    y = y - y.mean()
    den = np.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / den) if den > 1e-12 else 0.0


def count_lags(ref_speed: np.ndarray, reh_speed_on_ref_grid, grid: np.ndarray, windows,
               period: float, search_beats: float, context_beats: float,
               min_corr: float) -> list[dict]:
    """Measure the lag for each count.

    ``reh_speed_on_ref_grid(shift_sec)`` must return the rehearsal speed signal
    sampled at ``grid + shift_sec`` (already offset-corrected).
    Returns a list of {"lag_sec", "correlation", "ambiguous"} (or None values).
    """
    step = float(np.median(np.diff(grid)))
    max_shift = int(round(search_beats * period / step))
    shifts = np.arange(-max_shift, max_shift + 1) * step
    shifted = {round(s, 6): reh_speed_on_ref_grid(s) for s in shifts}
    results = []
    for _, start, end in windows:
        lo = start - context_beats * period
        hi = end + context_beats * period
        sel = (grid >= lo) & (grid < hi)
        if sel.sum() < 6 or ref_speed[sel].std() < 1e-6:
            results.append({"lag_sec": None, "correlation": None, "ambiguous": False})
            continue
        scores = np.array([_ncc(ref_speed[sel], shifted[round(s, 6)][sel]) for s in shifts])
        best = int(np.argmax(scores))
        best_corr = float(scores[best])
        # Ambiguity check: a clearly different shift that matches almost as well.
        far = np.abs(shifts - shifts[best]) > 0.3 * period
        runner_up = float(scores[far].max()) if far.any() else -1.0
        ambiguous = runner_up > best_corr - 0.05
        if best_corr < min_corr or ambiguous:
            results.append({"lag_sec": None, "correlation": round(best_corr, 3), "ambiguous": bool(ambiguous)})
        else:
            # Refine with a parabola through the neighbouring scores.
            lag = shifts[best]
            if 0 < best < len(scores) - 1:
                y0, y1, y2 = scores[best - 1], scores[best], scores[best + 1]
                den = y0 - 2 * y1 + y2
                if abs(den) > 1e-9:
                    lag += 0.5 * (y0 - y2) / den * step
            results.append({"lag_sec": float(lag), "correlation": round(best_corr, 3), "ambiguous": False})
    return results


def classify_lag(lag_sec: float | None, period: float, on_time_fraction: float) -> tuple[str, float | None]:
    """Return (status, score). Score = 100 * max(0, 1 - |lag| / half a beat)."""
    if lag_sec is None:
        return "unavailable", None
    if abs(lag_sec) <= on_time_fraction * period:
        status = "on_time"
    else:
        status = "late" if lag_sec > 0 else "early"
    score = 100.0 * max(0.0, 1.0 - abs(lag_sec) / (0.5 * period))
    return status, score
