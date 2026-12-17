#!/usr/bin/env bash
# Downloads the MediaPipe pose model into models/ (git-ignored). See download_models.ps1.
set -euo pipefail
mkdir -p models
curl -fL -o models/pose_landmarker_lite.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task
ls -lh models/pose_landmarker_lite.task
