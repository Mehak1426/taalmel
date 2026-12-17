"""The curated movement library (library/moves/*.json).

Each move file (schema ``taalmel.move.v1``) holds metadata (difficulty,
focus, whether it turns, coaching text) plus a pose recording of the move
itself and its beat boundaries. Entry/exit pose angles are stored in the file
AND recomputed here; a test checks they agree, so a stale file is caught.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .constants import JOINT_NAMES, MOVE_SCHEMA_VERSION
from .geometry import joint_angles, normalize, resample
from .pose_io import PoseSequence, parse_pose

DEFAULT_LIBRARY_DIR = Path(__file__).resolve().parents[3] / "library" / "moves"


class LibraryError(ValueError):
    pass


@dataclass
class Move:
    data: dict
    seq: PoseSequence
    beat_times: np.ndarray
    norm_xy: np.ndarray

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def counts(self) -> int:
        return int(self.data["counts"])

    @property
    def difficulty(self) -> int:
        return int(self.data["difficulty"])

    def angles_at(self, t: float) -> np.ndarray:
        ang, _ = joint_angles(self.norm_xy, self.seq.vis)
        return resample(self.seq.times, ang, np.array([t]))[0]

    @property
    def entry_angles(self) -> np.ndarray:
        return self.angles_at(float(self.beat_times[0]))

    @property
    def exit_angles(self) -> np.ndarray:
        return self.angles_at(float(self.beat_times[-1]))


def angles_dict(arr: np.ndarray) -> dict:
    return {name: (None if not np.isfinite(v) else round(float(v), 1)) for name, v in zip(JOINT_NAMES, arr)}


def parse_move(data: dict) -> Move:
    if data.get("schema_version") != MOVE_SCHEMA_VERSION:
        raise LibraryError(f"{data.get('id')}: schema_version must be {MOVE_SCHEMA_VERSION}")
    for key in ("id", "name", "counts", "difficulty", "focus", "has_turn", "beat_times_sec", "pose",
                "coaching", "provenance"):
        if key not in data:
            raise LibraryError(f"{data.get('id')}: missing field '{key}'")
    bt = np.asarray(data["beat_times_sec"], dtype=float)
    if len(bt) != int(data["counts"]) + 1 or np.any(np.diff(bt) <= 0):
        raise LibraryError(f"{data['id']}: beat_times_sec must have counts+1 increasing values")
    if int(data["difficulty"]) not in (1, 2, 3):
        raise LibraryError(f"{data['id']}: difficulty must be 1, 2 or 3")
    seq = parse_pose(data["pose"])
    if seq.times[0] > bt[0] + 1e-6 or seq.times[-1] < bt[-1] - 1e-6:
        raise LibraryError(f"{data['id']}: the pose recording must cover all beats")
    return Move(data=data, seq=seq, beat_times=bt, norm_xy=normalize(seq.xy))


def load_library(directory: str | Path | None = None) -> list[Move]:
    """Load every move file. Directory: argument, else $TAALMEL_LIBRARY_DIR,
    else library/moves in this repository."""
    d = Path(directory or os.environ.get("TAALMEL_LIBRARY_DIR") or DEFAULT_LIBRARY_DIR)
    files = sorted(d.glob("*.json"))
    if not files:
        raise LibraryError(f"no move files found in {d}")
    moves = []
    seen = set()
    for f in files:
        with open(f, "r", encoding="utf-8") as fh:
            m = parse_move(json.load(fh))
        if m.id in seen:
            raise LibraryError(f"duplicate move id {m.id}")
        seen.add(m.id)
        moves.append(m)
    return moves
