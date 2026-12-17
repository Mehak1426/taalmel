"""Call every TaalMel API endpoint once and check the answers.

Works against the local backend AND the deployed AWS API. Uses only the
Python standard library, so no extra installs.

    python scripts/smoke_test_api.py --base-url http://localhost:8787
    python scripts/smoke_test_api.py --base-url https://abc123.execute-api.ap-south-1.amazonaws.com

What it does (all with the synthetic sample poses, no personal data):
  1. GET  /v1/health
  2. POST /v1/sessions
  3. POST /v1/sessions/{id}/uploads   x2, then uploads two pose files exactly
     like the browser does (S3 presigned POST, or the local imitation)
  4. POST /v1/sessions/{id}/jobs      with the uploaded keys + manual timing
  5. GET  /v1/sessions/{id}/jobs/{job} until completed (polls every 2 s)
  6. GET  /v1/sessions/{id}/jobs/{job}/result
  7. POST /v1/sessions/{id}/coach     (en and hi)
  8. POST /v1/sessions/{id}/adapt     counts 17-20
  9. POST /v1/sessions/{id}/adapt/{a}/decision  accept
 10. POST /v1/sessions/{id}/practice  and wait for the practice job
 11. Negative checks: wrong token -> 401, other session key -> 400
Exit code 0 only if every check passed.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "tests" / "fixtures" / "sample"
FAILS: list[str] = []


def request(method, url, body=None, token=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Session-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw[:200].decode("utf-8", "replace")}


def multipart_post(url, fields: dict, file_bytes: bytes, content_type: str):
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="upload"\r\n'
                 f"Content-Type: {content_type}\r\n\r\n".encode() + file_bytes + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(url, data=b"".join(parts), method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as exc:
        return exc.code


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))
    if not ok:
        FAILS.append(name)
    return ok


def wait_job(base, sid, token, job_id, limit_sec):
    t0 = time.time()
    while time.time() - t0 < limit_sec:
        st, body = request("GET", f"{base}/v1/sessions/{sid}/jobs/{job_id}", token=token)
        if st != 200:
            return body
        if body["status"] in ("completed", "failed"):
            return body
        time.sleep(2)
    return {"status": "client_timeout"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8787")
    ap.add_argument("--job-timeout", type=int, default=240, help="seconds to wait for a job (cold starts are slow)")
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    print(f"Smoke testing {base}")

    st, health = request("GET", f"{base}/v1/health")
    if not check("health", st == 200 and health.get("status") == "ok", json.dumps(health)[:160]):
        return 1
    st, sess = request("POST", f"{base}/v1/sessions")
    check("create session", st == 201, f"status {st}")
    sid, tok = sess["session_id"], sess["session_token"]

    keys = {}
    for kind, fname in (("reference_pose", "reference.pose.json"), ("rehearsal_pose", "rehearsal_wrong_arm.pose.json")):
        data = (SAMPLES / fname).read_bytes()
        st, up = request("POST", f"{base}/v1/sessions/{sid}/uploads",
                         {"kind": kind, "content_type": "application/json", "size_bytes": len(data)}, tok)
        check(f"upload url ({kind})", st == 201, f"status {st}")
        code = multipart_post(up["upload"]["url"], up["upload"]["fields"], data, "application/json")
        check(f"upload file ({kind})", code in (200, 201, 204), f"HTTP {code}")
        keys[kind] = up["object_key"]

    manifest = json.loads((SAMPLES / "manifest.json").read_text())
    timing = {k: manifest["timing"][k] for k in ("bpm", "first_beat_sec", "rehearsal_offset_sec")}
    st, job = request("POST", f"{base}/v1/sessions/{sid}/jobs",
                      {"reference_pose_key": keys["reference_pose"], "rehearsal_pose_key": keys["rehearsal_pose"],
                       "timing": timing}, tok)
    check("create job -> 202", st == 202, json.dumps(job)[:160])
    final = wait_job(base, sid, tok, job["job_id"], args.job_timeout)
    check("job completed", final.get("status") == "completed", json.dumps(final)[:200])
    st, result = request("GET", f"{base}/v1/sessions/{sid}/jobs/{job['job_id']}/result", token=tok)
    flagged = {c["count"] for c in result.get("counts", []) for i in c.get("issues", []) if "shoulder" in i.get("joint", "")}
    check("result finds the planted wrong-arm mistake (counts 9-11)", st == 200 and {9, 10, 11} <= flagged,
          f"flagged counts {sorted(flagged)}")

    for lang in ("en", "hi"):
        st, coach = request("POST", f"{base}/v1/sessions/{sid}/coach", {"job_id": job["job_id"], "language": lang}, tok, 60)
        check(f"coach ({lang})", st == 200 and coach.get("notes"),
              f"source={coach.get('source')} fallback={coach.get('fallback_reason')}")

    st, prop = request("POST", f"{base}/v1/sessions/{sid}/adapt",
                       {"job_id": job["job_id"], "start_count": 17, "end_count": 20, "language": "en"}, tok, 60)
    check("adapt counts 17-20", st == 201 and prop.get("selected"), (prop.get("selected") or {}).get("move_id", str(prop)[:120]))
    aid = prop.get("adaptation_id")
    st, dec = request("POST", f"{base}/v1/sessions/{sid}/adapt/{aid}/decision", {"decision": "accept"}, tok)
    check("accept alternative", st == 200 and dec.get("status") == "accepted")
    data = (SAMPLES / "rehearsal_practice_alternative.pose.json").read_bytes()
    st, up = request("POST", f"{base}/v1/sessions/{sid}/uploads",
                     {"kind": "rehearsal_pose", "content_type": "application/json", "size_bytes": len(data)}, tok)
    multipart_post(up["upload"]["url"], up["upload"]["fields"], data, "application/json")
    st, pjob = request("POST", f"{base}/v1/sessions/{sid}/practice",
                       {"adaptation_id": aid, "rehearsal_pose_key": up["object_key"], "timing": timing}, tok)
    check("practice job -> 202", st == 202, json.dumps(pjob)[:160])
    final = wait_job(base, sid, tok, pjob.get("job_id", ""), args.job_timeout)
    check("practice job completed", final.get("status") == "completed", json.dumps(final)[:160])

    st, _ = request("GET", f"{base}/v1/sessions/{sid}/jobs/{job['job_id']}", token="wrong-token")
    check("wrong token is rejected (401)", st == 401, f"status {st}")
    st2, other = request("POST", f"{base}/v1/sessions")
    st, body = request("POST", f"{base}/v1/sessions/{other['session_id']}/jobs",
                       {"reference_pose_key": keys["reference_pose"], "rehearsal_pose_key": keys["rehearsal_pose"]},
                       other["session_token"])
    check("another session cannot use these files (400)", st == 400, body.get("error", {}).get("code", ""))

    print("\nRESULT:", "ALL PASSED" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
