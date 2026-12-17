# Downloads the MediaPipe pose model (~5.8 MB) into models\ (git-ignored).
# Needed ONLY for Python extraction (python -m taalmel_analysis.extract) or if you
# want the website to load the model from your own server instead of Google's.
$ErrorActionPreference = "Stop"
$url = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
New-Item -ItemType Directory -Force -Path "models" | Out-Null
Invoke-WebRequest -Uri $url -OutFile "models\pose_landmarker_lite.task"
$size = (Get-Item "models\pose_landmarker_lite.task").Length
Write-Host "Saved models\pose_landmarker_lite.task ($([math]::Round($size/1MB,1)) MB)"
