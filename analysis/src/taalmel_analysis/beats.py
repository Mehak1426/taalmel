"""Beat grids and musical counts.

A *count* is one beat interval: count 1 runs from beat 0 to beat 1, count 2
from beat 1 to beat 2, and so on. All times are seconds on the REFERENCE
video's timeline. The rehearsal timeline is the reference timeline shifted by
``rehearsal_offset_sec`` (positive = the music starts later in the rehearsal
video).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .constants import BPM_MAX, BPM_MIN


class TimingInputError(ValueError):
    """Raised for impossible timing input (e.g. BPM of 0)."""


@dataclass
class TimingBasis:
    """Everything the comparison needs to know about the music.

    method:
      "audio"       beats and offset were measured from the two soundtracks
      "manual"      the user typed BPM / first beat / offset
      "unavailable" no reliable beats; counts are fixed 1-second segments and
                    timing results are not reported
    """

    method: str
    beat_times: np.ndarray            # boundaries on the reference timeline
    bpm: float | None = None
    first_beat_sec: float | None = None
    rehearsal_offset_sec: float | None = None
    offset_method: str | None = None  # "audio" | "manual" | "motion_estimate" | None
    reason: str | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def beat_period(self) -> float:
        if len(self.beat_times) < 2:
            return 1.0
        return float(np.median(np.diff(self.beat_times)))

    @property
    def timing_available(self) -> bool:
        return self.method in ("audio", "manual") and self.rehearsal_offset_sec is not None \
            and self.offset_method in ("audio", "manual")

    def to_dict(self) -> dict:
        return {
            "method": self.method,
            "bpm": None if self.bpm is None else round(float(self.bpm), 2),
            "beat_period_sec": round(self.beat_period, 4),
            "first_beat_sec": None if self.first_beat_sec is None else round(float(self.first_beat_sec), 4),
            "rehearsal_offset_sec": None if self.rehearsal_offset_sec is None else round(float(self.rehearsal_offset_sec), 4),
            "offset_method": self.offset_method,
            "timing_available": self.timing_available,
            "reason": self.reason,
            "beat_times_sec": [round(float(b), 4) for b in self.beat_times],
        }


def validate_bpm(bpm: float) -> float:
    try:
        b = float(bpm)
    except (TypeError, ValueError) as exc:
        raise TimingInputError("BPM must be a number") from exc
    if not np.isfinite(b) or b < BPM_MIN or b > BPM_MAX:
        raise TimingInputError(f"BPM must be between {BPM_MIN:g} and {BPM_MAX:g}, got {bpm}")
    return b


def grid_from_bpm(bpm: float, first_beat_sec: float, end_sec: float) -> np.ndarray:
    """Evenly spaced beat boundaries from ``first_beat_sec`` up to ``end_sec``."""
    b = validate_bpm(bpm)
    if first_beat_sec is None or not np.isfinite(first_beat_sec) or first_beat_sec < 0:
        raise TimingInputError("first beat time must be a number >= 0 seconds")
    period = 60.0 / b
    n = int(np.floor((end_sec - first_beat_sec) / period + 1e-9))
    if n < 1:
        raise TimingInputError("the clip is shorter than one beat after the first beat")
    return first_beat_sec + period * np.arange(n + 1)


def fixed_segments(end_sec: float, segment_sec: float = 1.0) -> np.ndarray:
    """Fallback 'counts' when no beat information exists: 1-second segments."""
    n = max(1, int(np.floor(end_sec / segment_sec)))
    return segment_sec * np.arange(n + 1)


def count_windows(beat_times: np.ndarray) -> list[tuple[int, float, float]]:
    """[(count_number, start_sec, end_sec), ...] with 1-based count numbers."""
    return [(i + 1, float(beat_times[i]), float(beat_times[i + 1])) for i in range(len(beat_times) - 1)]
