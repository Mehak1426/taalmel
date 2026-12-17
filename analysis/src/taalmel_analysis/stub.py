"""STUB analysis module - real function names, FAKE results.

Purpose (from the team plan): the backend can wire up its job pipeline before
the real engine is ready. Set TAALMEL_ANALYSIS_IMPL=stub in the backend to use
this. Every result it returns is marked ``"is_stub": true`` and
``"source": {"is_sample_data": true}`` so it can never be mistaken for a
real analysis. Do NOT use it in the demo.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .constants import ANALYSIS_SCHEMA_VERSION


def analyze(reference, rehearsal, timing=None, params=None, job_id=None, session_id=None, kind="analyze",
            is_sample_data=True) -> dict:
    period = 0.6
    counts = []
    for i in range(1, 9):
        start = 1.0 + (i - 1) * period
        counts.append({
            "count": i, "ref_start_sec": round(start, 3), "ref_end_sec": round(start + period, 3),
            "rehearsal_start_sec": round(start, 3), "rehearsal_end_sec": round(start + period, 3),
            "confidence": 1.0, "low_confidence": False,
            "posture": {"score": None, "mean_error_deg": None},
            "timing": {"status": "unavailable", "lag_ms": None, "score": None, "correlation": None},
            "issues": [],
        })
    return {
        "schema_version": ANALYSIS_SCHEMA_VERSION, "job_id": job_id, "session_id": session_id, "kind": kind,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "is_stub": True,
        "source": {"reference_pose_source": "stub", "rehearsal_pose_source": "stub", "is_sample_data": True},
        "timing_basis": {"method": "unavailable", "bpm": None, "beat_period_sec": period, "first_beat_sec": 1.0,
                         "rehearsal_offset_sec": 0.0, "offset_method": None, "timing_available": False,
                         "reason": "stub module - no analysis performed",
                         "beat_times_sec": [round(1.0 + i * period, 3) for i in range(9)]},
        "mirror": {"detected": False, "normal_error_deg": None, "mirrored_error_deg": None},
        "alignment": {"method": "dtw_band", "band_sec": None, "analysis_fps": 15.0},
        "summary": {"posture_score": None, "timing_score": None, "overall_score": None, "counts_total": 8,
                    "counts_low_confidence": 0, "counts_with_issues": 0,
                    "timing_status_counts": {"on_time": 0, "early": 0, "late": 0, "unavailable": 8},
                    "median_lag_ms": None, "joint_mean_error_deg": {}},
        "counts": counts,
        "parameters": {},
        "warnings": ["STUB RESULT: no real analysis was performed."],
    }
