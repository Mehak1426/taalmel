"""Asynchronous analysis jobs.

Flow:
    POST /jobs      -> job record status "queued" + ONE async invocation of the
                       worker Lambda (or a local thread) -> HTTP 202
    worker          -> conditional update queued -> running (a duplicate event
                       fails this condition and stops), runs the analysis,
                       saves the result to storage, marks "completed"/"failed"
    GET /jobs/{id}  -> status; a job stuck in "running" longer than the
                       timeout is reported (and recorded) as failed

The worker never invokes any Lambda, so it cannot trigger itself in a loop.
"""
from __future__ import annotations

import json
import logging
import math
import re
import time
import uuid
from pathlib import Path

from ..errors import ApiError, bad_request, conflict, not_found
from .sessions import now_iso, session_pk
from .table import ConditionFailed
from .uploads import check_owned_key

log = logging.getLogger("taalmel.jobs")
JOB_ID_RE = re.compile(r"^[a-f0-9]{32}$")
SAMPLE_NAMES = ["rehearsal_correct", "rehearsal_late", "rehearsal_wrong_arm", "rehearsal_mirrored",
                "rehearsal_low_visibility"]


def job_sk(job_id: str) -> str:
    return f"JOB#{job_id}"


def validate_timing(timing) -> dict:
    """Optional manual timing typed by the user. Seconds everywhere."""
    if timing in (None, {}):
        return {}
    if not isinstance(timing, dict):
        raise bad_request("invalid_timing", "timing must be an object")
    out = {}
    if timing.get("bpm") is not None:
        bpm = timing["bpm"]
        if not isinstance(bpm, (int, float)) or isinstance(bpm, bool) or not (40 <= bpm <= 240):
            raise bad_request("invalid_timing", "bpm must be a number between 40 and 240")
        out["bpm"] = float(bpm)
    if timing.get("first_beat_sec") is not None:
        fb = timing["first_beat_sec"]
        if not isinstance(fb, (int, float)) or isinstance(fb, bool) or not (0 <= fb <= 120):
            raise bad_request("invalid_timing", "first_beat_sec must be between 0 and 120 seconds")
        out["first_beat_sec"] = float(fb)
    if timing.get("rehearsal_offset_sec") is not None:
        off = timing["rehearsal_offset_sec"]
        if not isinstance(off, (int, float)) or isinstance(off, bool) or not math.isfinite(off) or abs(off) > 60:
            raise bad_request("invalid_timing", "rehearsal_offset_sec must be between -60 and 60 seconds")
        out["rehearsal_offset_sec"] = float(off)
    return out


class JobService:
    def __init__(self, settings, storage, table, invoker):
        self.settings = settings
        self.storage = storage
        self.table = table
        self.invoker = invoker

    # ------------------------------------------------------------------ API
    def _stage_sample(self, session_id: str, name: str) -> dict:
        if not self.settings.allow_samples:
            raise bad_request("samples_disabled", "Sample data is disabled on this server.")
        if name not in SAMPLE_NAMES:
            raise bad_request("invalid_sample", f"sample must be one of {SAMPLE_NAMES}")
        root = Path(self.settings.samples_dir)
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        keys = {}
        for kind, fname in (("reference_pose", manifest["reference"]), ("rehearsal_pose", f"{name}.pose.json")):
            key = f"sessions/{session_id}/uploads/{kind}/{uuid.uuid4().hex}.json"
            self.storage.copy_from_file(str(root / fname), key, "application/json")
            keys[kind] = key
        timing = {k: manifest["timing"][k] for k in ("bpm", "first_beat_sec", "rehearsal_offset_sec")}
        return {"reference_pose_key": keys["reference_pose"], "rehearsal_pose_key": keys["rehearsal_pose"],
                "timing": timing, "is_sample_data": True, "sample_name": name}

    def create(self, session_id: str, body: dict, kind: str = "analyze", extra_inputs: dict | None = None) -> dict:
        if body.get("sample"):
            inputs = self._stage_sample(session_id, body["sample"])
        else:
            s, st = self.settings, self.storage
            inputs = {
                "reference_pose_key": check_owned_key(st, s, session_id, body.get("reference_pose_key"), "reference_pose"),
                "rehearsal_pose_key": check_owned_key(st, s, session_id, body.get("rehearsal_pose_key"), "rehearsal_pose"),
                "reference_video_key": check_owned_key(st, s, session_id, body.get("reference_video_key"), "reference_video", False),
                "rehearsal_video_key": check_owned_key(st, s, session_id, body.get("rehearsal_video_key"), "rehearsal_video", False),
                "timing": validate_timing(body.get("timing")),
                "is_sample_data": False,
            }
        if extra_inputs:
            inputs.update(extra_inputs)
        try:
            self.table.increment_below(session_pk(session_id), "META", "jobs_created",
                                       self.settings.max_jobs_per_session)
        except ConditionFailed:
            raise ApiError(429, "too_many_jobs",
                           f"This session already ran {self.settings.max_jobs_per_session} jobs. Start a new session.")
        job_id = uuid.uuid4().hex
        item = {
            "pk": session_pk(session_id), "sk": job_sk(job_id), "job_id": job_id, "kind": kind,
            "status": "queued", "inputs": inputs, "created_at": now_iso(), "updated_at": int(time.time()),
            "expires_at": int(time.time()) + self.settings.session_ttl_days * 86400,
        }
        self.table.put_new(item)
        try:
            self.invoker.invoke({"action": "process_job", "source": "taalmel-api",
                                 "session_id": session_id, "job_id": job_id})
        except Exception:  # noqa: BLE001 - report as a clean API error
            log.exception("worker dispatch failed for job %s", job_id)
            self._fail(session_id, job_id, "queued", "dispatch_failed", "The analysis worker could not be started.")
            raise ApiError(503, "dispatch_failed", "The analysis worker could not be started. Please try again.")
        return {"job_id": job_id, "status": "queued", "kind": kind}

    def get(self, session_id: str, job_id: str) -> dict:
        if not JOB_ID_RE.match(job_id or ""):
            raise not_found("Job")
        item = self.table.get(session_pk(session_id), job_sk(job_id))
        if not item:
            raise not_found("Job")
        if item["status"] in ("queued", "running") and time.time() - item["updated_at"] > self.settings.job_timeout_sec:
            try:
                item = self._fail(session_id, job_id, item["status"], "timeout",
                                  "The analysis took too long and was stopped. Try shorter clips.")
            except ConditionFailed:
                item = self.table.get(session_pk(session_id), job_sk(job_id))
        return {
            "job_id": job_id, "kind": item["kind"], "status": item["status"],
            "created_at": item["created_at"], "result_available": item["status"] == "completed",
            "is_sample_data": bool(item["inputs"].get("is_sample_data")),
            "error": item.get("error"),
        }

    def result(self, session_id: str, job_id: str) -> dict:
        job = self.get(session_id, job_id)
        if job["status"] != "completed":
            raise conflict("job_not_completed", f"The job is {job['status']}, not completed.", status=job["status"])
        item = self.table.get(session_pk(session_id), job_sk(job_id))
        return self.storage.get_json(item["result_key"])

    def record(self, session_id: str, job_id: str) -> dict:
        item = self.table.get(session_pk(session_id), job_sk(job_id)) if JOB_ID_RE.match(job_id or "") else None
        if not item:
            raise not_found("Job")
        return item

    # ---------------------------------------------------------------- worker
    def _fail(self, session_id, job_id, expected_status, code, message):
        return self.table.update_if(session_pk(session_id), job_sk(job_id), "status", expected_status, {
            "status": "failed", "error": {"code": code, "message": message}, "updated_at": int(time.time())})

    def process(self, session_id: str, job_id: str, runner) -> str:
        """Run one job. Returns the final status, or 'skipped' for duplicates."""
        try:
            item = self.table.update_if(session_pk(session_id), job_sk(job_id), "status", "queued",
                                        {"status": "running", "updated_at": int(time.time())})
        except ConditionFailed:
            log.info("job %s is not queued any more (duplicate event?) - skipping", job_id)
            return "skipped"
        try:
            result = runner(item)
        except ApiError as exc:
            self._fail(session_id, job_id, "running", exc.code, exc.message)
            return "failed"
        except Exception:  # noqa: BLE001
            log.exception("job %s failed", job_id)
            self._fail(session_id, job_id, "running", "analysis_error",
                       "The analysis failed. Check that both clips show one person clearly.")
            return "failed"
        key = f"sessions/{session_id}/results/{job_id}.json"
        self.storage.put_json(key, result)
        try:
            self.table.update_if(session_pk(session_id), job_sk(job_id), "status", "running",
                                 {"status": "completed", "result_key": key, "updated_at": int(time.time())})
        except ConditionFailed:
            return "failed"  # timed out meanwhile; result is stored but job stays failed
        return "completed"
