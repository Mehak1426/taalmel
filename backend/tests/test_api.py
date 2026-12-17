"""Backend tests. Local mode uses files on disk; AWS mode uses moto's
in-memory S3/DynamoDB. Neither proves a REAL AWS deployment works: use
scripts/smoke_test_api.py against the deployed URL for that."""
import base64
import json
import time

import pytest
from backend_helpers import Client, read_sample


def upload_pose(c, kind, data: bytes):
    status, up = c.call("POST", c.s("/uploads"), {"kind": kind, "content_type": "application/json", "size_bytes": len(data)})
    assert status == 201, up
    c.app.storage.put_bytes(up["object_key"], data, "application/json") if hasattr(c.app.storage, "put_bytes") else \
        c.app.storage.s3.put_object(Bucket=c.app.storage.bucket, Key=up["object_key"], Body=data, ContentType="application/json")
    return up["object_key"]


# ------------------------------------------------------------------ basics
def test_health(local_app):
    status, body = Client(local_app).call("GET", "/v1/health")
    assert status == 200 and body["status"] == "ok" and "en" in body["languages"] and "hi" in body["languages"]
    assert "ta" not in body["languages"], "Tamil stays off until a fluent speaker reviews it"


def test_unknown_route_and_wrong_method(local_app):
    c = Client(local_app)
    assert c.call("GET", "/v1/nope")[0] == 404
    assert c.call("GET", "/v1/sessions")[0] == 405


def test_invalid_json_body(client):
    status, body = client.app.handle("POST", client.s("/jobs"), {"X-Session-Token": client.token}, "{not json", "")
    assert status == 400 and body["error"]["code"] == "invalid_json"


# ------------------------------------------------------------------ auth
def test_requests_without_or_with_wrong_token_are_rejected(client):
    assert client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"}, token=False)[0] == 401
    good = client.token
    client.token = "wrong"
    status, body = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"})
    assert status == 401 and body["error"]["code"] == "unauthorized"
    client.token = good


def test_one_session_cannot_use_another_sessions_token_or_files(local_app):
    a, b = Client(local_app), Client(local_app)
    a.new_session(), b.new_session()
    key = upload_pose(a, "reference_pose", read_sample("reference.pose.json"))
    # b's token on a's session -> 401
    b_sid = b.sid
    b.sid = a.sid
    assert b.call("GET", b.s("/jobs/" + "0" * 32))[0] == 401
    b.sid = b_sid
    # b referencing a's object key -> rejected as not found (no information leak)
    reh = upload_pose(b, "rehearsal_pose", read_sample("rehearsal_correct.pose.json"))
    status, body = b.call("POST", b.s("/jobs"), {"reference_pose_key": key, "rehearsal_pose_key": reh})
    assert status == 400 and body["error"]["code"] == "object_not_found"


def test_malformed_session_id(local_app):
    status, _ = Client(local_app).call("POST", "/v1/sessions/../../etc/jobs", {"sample": "x"})
    assert status in (401, 404)


# ------------------------------------------------------------------ uploads
@pytest.mark.parametrize("body,code", [
    ({"kind": "selfie", "content_type": "image/png", "size_bytes": 10}, "invalid_kind"),
    ({"kind": "reference_video", "content_type": "image/png", "size_bytes": 10}, "unsupported_file_type"),
    ({"kind": "reference_video", "content_type": "video/mp4", "size_bytes": 0}, "invalid_size"),
    ({"kind": "reference_video", "content_type": "video/mp4", "size_bytes": 999 * 1024 * 1024}, "file_too_large"),
])
def test_upload_validation(client, body, code):
    status, data = client.call("POST", client.s("/uploads"), body)
    assert status == 400 and data["error"]["code"] == code


def test_s3_presigned_post_enforces_size_and_type(aws_app):
    c = Client(aws_app)
    c.new_session()
    status, up = c.call("POST", c.s("/uploads"), {"kind": "rehearsal_video", "content_type": "video/mp4", "size_bytes": 1000})
    assert status == 201
    assert up["upload"]["method"] == "POST"
    policy = json.loads(base64.b64decode(up["upload"]["fields"]["policy"]))
    conds = policy["conditions"]
    assert ["content-length-range", 1, 50 * 1024 * 1024] in conds
    assert {"Content-Type": "video/mp4"} in conds
    assert up["object_key"].startswith(f"sessions/{c.sid}/uploads/rehearsal_video/")


# ------------------------------------------------------------------ jobs
def test_sample_job_runs_real_analysis(client):
    status, job = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_late"})
    assert status == 202 and job["status"] == "queued"
    status, st = client.call("GET", client.s(f"/jobs/{job['job_id']}"))
    assert st["status"] == "completed" and st["is_sample_data"] is True
    status, result = client.call("GET", client.s(f"/jobs/{job['job_id']}/result"))
    assert status == 200
    assert result["source"]["is_sample_data"] is True
    assert result["summary"]["timing_status_counts"]["late"] >= 20
    assert result["audio_sync"]["status"] == "skipped"


def test_uploaded_pose_job_with_manual_timing(client):
    ref = upload_pose(client, "reference_pose", read_sample("reference.pose.json"))
    reh = upload_pose(client, "rehearsal_pose", read_sample("rehearsal_wrong_arm.pose.json"))
    status, job = client.call("POST", client.s("/jobs"), {
        "reference_pose_key": ref, "rehearsal_pose_key": reh,
        "timing": {"bpm": 100, "first_beat_sec": 1.0, "rehearsal_offset_sec": 0.4}})
    assert status == 202
    result = client.call("GET", client.s(f"/jobs/{job['job_id']}/result"))[1]
    assert result["timing_basis"]["method"] == "manual"
    assert result["source"]["is_sample_data"] is False
    flagged = {c["count"] for c in result["counts"] if any(i.get("joint", "").endswith("shoulder") for i in c["issues"])}
    assert {9, 10, 11} <= flagged


@pytest.mark.parametrize("timing", [{"bpm": 0}, {"bpm": "fast"}, {"first_beat_sec": -1}, {"rehearsal_offset_sec": 999}])
def test_invalid_manual_timing_rejected(client, timing):
    ref = upload_pose(client, "reference_pose", read_sample("reference.pose.json"))
    reh = upload_pose(client, "rehearsal_pose", read_sample("rehearsal_correct.pose.json"))
    status, body = client.call("POST", client.s("/jobs"), {"reference_pose_key": ref, "rehearsal_pose_key": reh, "timing": timing})
    assert status == 400 and body["error"]["code"] == "invalid_timing"


def test_bad_pose_file_fails_cleanly(client):
    ref = upload_pose(client, "reference_pose", b'{"schema_version": "nope"}')
    reh = upload_pose(client, "rehearsal_pose", read_sample("rehearsal_correct.pose.json"))
    status, job = client.call("POST", client.s("/jobs"), {"reference_pose_key": ref, "rehearsal_pose_key": reh})
    st = client.call("GET", client.s(f"/jobs/{job['job_id']}"))[1]
    assert st["status"] == "failed" and st["error"]["code"] == "pose_format_error"
    assert client.call("GET", client.s(f"/jobs/{job['job_id']}/result"))[0] == 409


def test_duplicate_worker_event_is_skipped(client):
    status, job = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"})
    event = client.app.invoker.events[-1]
    assert client.app.handle_worker_event(event)["status"] == "skipped"
    assert client.call("GET", client.s(f"/jobs/{job['job_id']}"))[1]["status"] == "completed"


@pytest.mark.parametrize("event", [{}, {"action": "process_job"}, {"source": "s3", "action": "process_job"},
                                   {"source": "taalmel-api", "action": "process_job", "session_id": "../x", "job_id": "y"}])
def test_worker_ignores_unexpected_events(local_app, event):
    assert local_app.handle_worker_event(event)["status"] == "ignored"


def test_job_stuck_running_is_reported_as_timeout(local_app):
    class NoopInvoker:
        def invoke(self, payload):
            self.payload = payload

    local_app.jobs.invoker = NoopInvoker()
    c = Client(local_app)
    c.new_session()
    job = c.call("POST", c.s("/jobs"), {"sample": "rehearsal_correct"})[1]
    assert c.call("GET", c.s(f"/jobs/{job['job_id']}/result"))[0] == 409   # still queued
    from taalmel_backend.services.jobs import job_sk
    from taalmel_backend.services.sessions import session_pk

    rec = local_app.table.get(session_pk(c.sid), job_sk(job["job_id"]))
    rec["updated_at"] = int(time.time()) - 10_000
    local_app.table.put(rec)
    st = c.call("GET", c.s(f"/jobs/{job['job_id']}"))[1]
    assert st["status"] == "failed" and st["error"]["code"] == "timeout"


def test_job_limit_per_session(local_app, monkeypatch):
    object.__setattr__(local_app.settings, "max_jobs_per_session", 2)
    c = Client(local_app)
    c.new_session()
    assert c.call("POST", c.s("/jobs"), {"sample": "rehearsal_correct"})[0] == 202
    assert c.call("POST", c.s("/jobs"), {"sample": "rehearsal_correct"})[0] == 202
    status, body = c.call("POST", c.s("/jobs"), {"sample": "rehearsal_correct"})
    assert status == 429 and body["error"]["code"] == "too_many_jobs"


def test_full_flow_on_moto_aws(aws_app):
    """Same flow against moto's fake S3/DynamoDB (checks the AWS code paths)."""
    c = Client(aws_app)
    c.new_session()
    job = c.call("POST", c.s("/jobs"), {"sample": "rehearsal_mirrored"})[1]
    result = c.call("GET", c.s(f"/jobs/{job['job_id']}/result"))[1]
    assert result["mirror"]["detected"] is True
    coaching = c.call("POST", c.s("/coach"), {"job_id": job["job_id"], "language": "hi"})[1]
    assert coaching["source"] == "template" and coaching["language"] == "hi"


# ------------------------------------------------------------------ adapt + practice
def test_adapt_decide_and_practice(client):
    job = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"})[1]
    status, prop = client.call("POST", client.s("/adapt"), {"job_id": job["job_id"], "start_count": 17, "end_count": 20, "language": "hi"})
    assert status == 201, prop
    assert prop["selected"]["move_id"]
    assert prop["explanation"]["language"] == "hi" and prop["explanation"]["steps"]
    assert len(prop["preview"]["alternative_frames"]) == len(prop["preview"]["original_frames"])
    aid = prop["adaptation_id"]
    # Practising before accepting is refused.
    assert client.call("POST", client.s("/practice"), {"adaptation_id": aid})[0] == 409
    assert client.call("POST", client.s(f"/adapt/{aid}/decision"), {"decision": "accept"})[1]["status"] == "accepted"
    status, pjob = client.call("POST", client.s("/practice"), {"adaptation_id": aid})
    assert status == 202 and pjob["kind"] == "practice"
    res = client.call("GET", client.s(f"/jobs/{pjob['job_id']}/result"))[1]
    assert res["kind"] == "practice" and res["adaptation_id"] == aid
    section = [c["posture"]["score"] for c in res["counts"] if 17 <= c["count"] <= 20]
    assert min(section) >= 80, "the sample learner performs the accepted move"


@pytest.mark.parametrize("body,status", [
    ({"start_count": 0, "end_count": 4}, 400), ({"start_count": 30, "end_count": 40}, 400),
    ({"start_count": 17, "end_count": 20, "language": "fr"}, 400), ({"start_count": "17", "end_count": 20}, 400),
])
def test_adapt_validation(client, body, status):
    job = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"})[1]
    assert client.call("POST", client.s("/adapt"), dict(body, job_id=job["job_id"]))[0] == status


def test_keep_original_and_bad_decision(client):
    job = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"})[1]
    aid = client.call("POST", client.s("/adapt"), {"job_id": job["job_id"], "start_count": 17, "end_count": 20})[1]["adaptation_id"]
    assert client.call("POST", client.s(f"/adapt/{aid}/decision"), {"decision": "maybe"})[0] == 400
    assert client.call("POST", client.s(f"/adapt/{aid}/decision"), {"decision": "keep_original"})[1]["status"] == "kept_original"
    assert client.call("POST", client.s(f"/adapt/{'f' * 32}/decision"), {"decision": "accept"})[0] == 404


def test_no_match_section_cannot_be_accepted(client):
    job = client.call("POST", client.s("/jobs"), {"sample": "rehearsal_correct"})[1]
    prop = client.call("POST", client.s("/adapt"), {"job_id": job["job_id"], "start_count": 17, "end_count": 19})[1]
    assert prop["selected"] is None and prop["no_match_reason"]
    assert client.call("POST", client.s(f"/adapt/{prop['adaptation_id']}/decision"), {"decision": "accept"})[0] == 409


# ------------------------------------------------------------------ Lambda entry points
def test_lambda_api_handler_event_shape(tmp_path, monkeypatch):
    from backend_helpers import base_env

    for k, v in base_env(tmp_path, "local").items():
        monkeypatch.setenv(k, v)
    import taalmel_backend.api.handler as h

    h._APP = None
    event = {"rawPath": "/v1/health", "requestContext": {"http": {"method": "GET"}, "stage": "$default"}, "headers": {}}
    out = h.lambda_handler(event, None)
    assert out["statusCode"] == 200 and json.loads(out["body"])["status"] == "ok"
    event = {"rawPath": "/v1/sessions", "requestContext": {"http": {"method": "POST"}}, "headers": {},
             "body": base64.b64encode(b"{}").decode(), "isBase64Encoded": True}
    assert h.lambda_handler(event, None)["statusCode"] == 201
    h._APP = None
