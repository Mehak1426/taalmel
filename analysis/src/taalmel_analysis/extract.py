"""Extract MediaPipe pose landmarks from a video file with Python.

This is the OFFLINE / fallback path (the app normally extracts poses in the
browser). Bhavagna uses it on Day 1 to turn the team's own recordings into
pose JSON test data, and it is the fallback if browser extraction fails.

Requires the optional dependencies in analysis/requirements-extract.txt and a
pose model file. Download the model with scripts/download_models.ps1 (Windows)
or scripts/download_models.sh (macOS/Linux).

Usage (from the repository root):
    python -m taalmel_analysis.extract --video my_clip.mp4 --model models/pose_landmarker_lite.task \
        --out tests/fixtures/private/my_clip.pose.json --fps 15
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .constants import NUM_LANDMARKS, POSE_SCHEMA_VERSION


def extract(video_path: str, model_path: str, target_fps: float = 15.0) -> dict:
    try:
        import cv2  # type: ignore
        import mediapipe as mp  # type: ignore
        from mediapipe.tasks.python import BaseOptions, vision  # type: ignore
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise SystemExit("Install the extraction extras first: pip install -r analysis/requirements-extract.txt") from exc
    if not Path(model_path).exists():
        raise SystemExit(f"Model file not found: {model_path}. Run scripts/download_models first.")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise SystemExit(f"Could not open video: {video_path}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, int(round(src_fps / target_fps)))

    options = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
    )
    frames = []
    idx = 0
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            if idx % step == 0:
                # Use the container's real timestamp, not idx / fps, so
                # variable-frame-rate phone videos keep correct timing.
                t_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = landmarker.detect_for_video(image, int(t_ms))
                if result.pose_landmarks:
                    lms = [[round(l.x, 5), round(l.y, 5), round(l.z, 5), round(getattr(l, "visibility", 0.0) or 0.0, 3)]
                           for l in result.pose_landmarks[0]]
                    if len(lms) != NUM_LANDMARKS:
                        lms = None
                else:
                    lms = None
                if not frames or t_ms / 1000.0 > frames[-1]["t"]:
                    frames.append({"t": round(t_ms / 1000.0, 4), "landmarks": lms})
            idx += 1
    cap.release()
    return {
        "schema_version": POSE_SCHEMA_VERSION,
        "source": "python-mediapipe",
        "video_key": None,
        "fps": target_fps,
        "width": width,
        "height": height,
        "frames": frames,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Extract pose JSON from a video with MediaPipe (Python).")
    ap.add_argument("--video", required=True)
    ap.add_argument("--model", required=True, help="path to pose_landmarker_*.task")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=15.0)
    args = ap.parse_args(argv)
    data = extract(args.video, args.model, args.fps)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"))
    found = sum(1 for f in data["frames"] if f["landmarks"])
    print(f"Wrote {args.out}: {len(data['frames'])} frames, person found in {found}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
