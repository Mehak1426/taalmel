"""Load and validate pose files (schema ``taalmel.pose.v1``).

A pose file is JSON produced by the browser (MediaPipe JS), by
``scripts/extract_poses.py`` (MediaPipe Python) or by the synthetic fixture
generator. See contracts/schemas/pose.schema.json for the exact format.

Units:
* ``t`` is seconds from the start of the video.
* ``x`` and ``y`` are MediaPipe's normalised image coordinates (0..1).
* ``visibility`` is 0..1. A landmark written as ``null`` is invalid/missing.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .constants import NUM_LANDMARKS, POSE_SCHEMA_VERSION


class PoseFormatError(ValueError):
    """Raised when a pose file does not follow the contract."""


@dataclass
class PoseSequence:
    """Pose data as numpy arrays.

    times: (T,) seconds, strictly increasing.
    xy:    (T, 33, 2) coordinates in *pixel-like* units (x*width, y*height) so
           that angles are not distorted by the video's aspect ratio.
           NaN where the landmark is missing.
    vis:   (T, 33) visibility 0..1 (0 where missing).
    """

    times: np.ndarray
    xy: np.ndarray
    vis: np.ndarray
    width: int
    height: int
    fps: float
    source: str
    video_key: str | None = None
    meta: dict | None = None

    @property
    def duration(self) -> float:
        return float(self.times[-1]) if len(self.times) else 0.0


def parse_pose(data: dict[str, Any]) -> PoseSequence:
    """Convert a pose JSON dict into a :class:`PoseSequence`.

    Raises PoseFormatError with a readable message if the data is unusable.
    """
    if not isinstance(data, dict):
        raise PoseFormatError("pose data must be a JSON object")
    if data.get("schema_version") != POSE_SCHEMA_VERSION:
        raise PoseFormatError(
            f"schema_version must be '{POSE_SCHEMA_VERSION}', got {data.get('schema_version')!r}"
        )
    try:
        width = int(data["width"])
        height = int(data["height"])
        fps = float(data["fps"])
        frames = data["frames"]
    except (KeyError, TypeError, ValueError) as exc:
        raise PoseFormatError(f"missing or invalid field: {exc}") from exc
    if width <= 0 or height <= 0:
        raise PoseFormatError("width and height must be positive")
    if not isinstance(frames, list) or len(frames) < 2:
        raise PoseFormatError("frames must be a list with at least 2 frames")

    n = len(frames)
    times = np.empty(n, dtype=float)
    xy = np.full((n, NUM_LANDMARKS, 2), np.nan, dtype=float)
    vis = np.zeros((n, NUM_LANDMARKS), dtype=float)

    for i, frame in enumerate(frames):
        try:
            times[i] = float(frame["t"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PoseFormatError(f"frame {i}: missing or invalid 't'") from exc
        lms = frame.get("landmarks")
        if lms is None:
            continue  # whole frame missing (no person detected)
        if not isinstance(lms, list) or len(lms) != NUM_LANDMARKS:
            raise PoseFormatError(f"frame {i}: landmarks must be a list of {NUM_LANDMARKS} entries or null")
        for j, lm in enumerate(lms):
            if lm is None:
                continue
            if not isinstance(lm, (list, tuple)) or len(lm) < 4:
                raise PoseFormatError(f"frame {i}, landmark {j}: expected [x, y, z, visibility]")
            x, y, v = lm[0], lm[1], lm[3]
            if x is None or y is None:
                continue
            xy[i, j, 0] = float(x) * width
            xy[i, j, 1] = float(y) * height
            vis[i, j] = float(v) if v is not None else 0.0

    if np.any(np.diff(times) <= 0):
        raise PoseFormatError("frame times must be strictly increasing")
    if not np.isfinite(times).all():
        raise PoseFormatError("frame times must be finite numbers")

    return PoseSequence(
        times=times, xy=xy, vis=np.clip(vis, 0.0, 1.0), width=width, height=height,
        fps=fps, source=str(data.get("source", "unknown")),
        video_key=data.get("video_key"), meta=data.get("meta"),
    )


def load_pose(path: str | Path) -> PoseSequence:
    with open(path, "r", encoding="utf-8") as fh:
        return parse_pose(json.load(fh))


def sequence_to_dict(seq: PoseSequence, source: str | None = None, round_to: int = 4) -> dict:
    """Convert a PoseSequence back to the JSON contract (used for splicing)."""
    frames = []
    for i, t in enumerate(seq.times):
        lms = []
        any_valid = False
        for j in range(NUM_LANDMARKS):
            x, y = seq.xy[i, j]
            if np.isnan(x) or np.isnan(y):
                lms.append(None)
            else:
                any_valid = True
                lms.append([round(x / seq.width, round_to), round(y / seq.height, round_to), 0.0,
                            round(float(seq.vis[i, j]), 3)])
        frames.append({"t": round(float(t), 4), "landmarks": lms if any_valid else None})
    out = {
        "schema_version": POSE_SCHEMA_VERSION,
        "source": source or seq.source,
        "video_key": seq.video_key,
        "fps": seq.fps,
        "width": seq.width,
        "height": seq.height,
        "frames": frames,
    }
    if seq.meta:
        out["meta"] = seq.meta
    return out
