"""All backend settings come from environment variables (never from code).

Copy backend/.env.example to backend/.env for local development. In AWS, the
SAM template (infra/template.yaml) sets these on the Lambda functions.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _first_existing(*paths) -> str:
    for p in paths:
        if p and Path(p).exists():
            return str(p)
    return str(paths[-1])


@dataclass(frozen=True)
class Settings:
    mode: str                     # "local" (laptop, no AWS) or "aws"
    bucket: str | None
    table: str | None
    worker_function: str | None
    region: str | None
    allowed_origin: str
    max_video_bytes: int
    max_pose_bytes: int
    presign_expiry_sec: int
    session_ttl_days: int
    max_jobs_per_session: int
    job_timeout_sec: int
    coach_provider: str           # "bedrock" or "template"
    bedrock_model_id: str | None
    analysis_impl: str            # "real" or "stub"
    allow_samples: bool
    enable_tamil: bool
    local_data_dir: str
    coaching_dir: str
    samples_dir: str

    @property
    def languages(self) -> list[str]:
        return ["en", "hi"] + (["ta"] if self.enable_tamil else [])


def load_settings() -> Settings:
    mode = os.environ.get("TAALMEL_MODE", "local").lower()
    if mode not in ("local", "aws"):
        raise ValueError("TAALMEL_MODE must be 'local' or 'aws'")
    return Settings(
        mode=mode,
        bucket=os.environ.get("TAALMEL_BUCKET"),
        table=os.environ.get("TAALMEL_TABLE"),
        worker_function=os.environ.get("TAALMEL_WORKER_FUNCTION"),
        region=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION"),
        allowed_origin=os.environ.get("TAALMEL_ALLOWED_ORIGIN", "http://localhost:5173"),
        max_video_bytes=int(float(os.environ.get("TAALMEL_MAX_VIDEO_MB", "50")) * 1024 * 1024),
        max_pose_bytes=int(float(os.environ.get("TAALMEL_MAX_POSE_MB", "8")) * 1024 * 1024),
        presign_expiry_sec=int(os.environ.get("TAALMEL_PRESIGN_EXPIRY_SEC", "300")),
        session_ttl_days=int(os.environ.get("TAALMEL_SESSION_TTL_DAYS", "3")),
        max_jobs_per_session=int(os.environ.get("TAALMEL_MAX_JOBS_PER_SESSION", "25")),
        job_timeout_sec=int(os.environ.get("TAALMEL_JOB_TIMEOUT_SEC", "600")),
        coach_provider=os.environ.get("TAALMEL_COACH_PROVIDER", "template").lower(),
        bedrock_model_id=os.environ.get("TAALMEL_BEDROCK_MODEL_ID") or None,
        analysis_impl=os.environ.get("TAALMEL_ANALYSIS_IMPL", "real").lower(),
        allow_samples=_bool("TAALMEL_ALLOW_SAMPLES", True),
        enable_tamil=_bool("TAALMEL_ENABLE_TAMIL", False),
        local_data_dir=os.environ.get("TAALMEL_LOCAL_DATA_DIR", str(REPO_ROOT / ".local-data")),
        coaching_dir=os.environ.get("TAALMEL_COACHING_DIR") or _first_existing(
            "/var/task/contracts/coaching", REPO_ROOT / "contracts" / "coaching"),
        samples_dir=os.environ.get("TAALMEL_SAMPLES_DIR") or _first_existing(
            "/var/task/samples", REPO_ROOT / "tests" / "fixtures" / "sample"),
    )
