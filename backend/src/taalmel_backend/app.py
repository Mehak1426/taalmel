"""Wires the services together and defines the HTTP routes.

One ``App`` object is created per Lambda container (or per local server) and
reused across requests. Routes are plain regular expressions: no web
framework, so there is very little to learn and nothing extra to install.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import threading

from .config import load_settings
from .errors import ApiError, bad_request
from .services.adapt_service import AdaptService
from .services.coach import CoachService, Templates
from .services.jobs import JobService
from .services.runner import run_analysis_job
from .services.sessions import authorize, create_session
from .services.storage import make_storage
from .services.table import make_table
from .services.uploads import create_upload

log = logging.getLogger("taalmel.app")
API_VERSION = "v1"
MAX_BODY_BYTES = 64 * 1024


class LambdaInvoker:
    """Starts the worker Lambda asynchronously (InvocationType=Event)."""

    def __init__(self, function_name: str, region: str | None, client=None):
        import boto3

        self.function_name = function_name
        self.client = client or boto3.client("lambda", region_name=region)

    def invoke(self, payload: dict) -> None:
        self.client.invoke(FunctionName=self.function_name, InvocationType="Event",
                           Payload=json.dumps(payload).encode("utf-8"))


class ThreadInvoker:
    """Local mode: run the worker in a background thread of this process."""

    def __init__(self):
        self.app = None

    def invoke(self, payload: dict) -> None:
        threading.Thread(target=self.app.handle_worker_event, args=(payload,), daemon=True).start()


class InlineInvoker:
    """Tests: run the worker immediately, in the same thread."""

    def __init__(self):
        self.app = None
        self.events = []

    def invoke(self, payload: dict) -> None:
        self.events.append(payload)
        self.app.handle_worker_event(payload)


class App:
    def __init__(self, settings=None, storage=None, table=None, invoker=None, coach_provider=None):
        self.settings = settings or load_settings()
        s = self.settings
        self.storage = storage or make_storage(s)
        self.table = table or make_table(s)
        if invoker is None:
            invoker = LambdaInvoker(s.worker_function, s.region) if s.mode == "aws" else ThreadInvoker()
        if hasattr(invoker, "app"):
            invoker.app = self
        self.invoker = invoker
        self.jobs = JobService(s, self.storage, self.table, invoker)
        self.coach = CoachService(s, self.table, Templates(s.coaching_dir), coach_provider)
        self.adapt = AdaptService(s, self.storage, self.table, self.jobs, self.coach)
        sid = r"(?P<sid>[^/]+)"
        self.routes = [
            ("GET", r"^/v1/health$", self.health, False),
            ("POST", r"^/v1/sessions$", self.new_session, False),
            ("POST", rf"^/v1/sessions/{sid}/uploads$", self.uploads, True),
            ("POST", rf"^/v1/sessions/{sid}/jobs$", self.create_job, True),
            ("GET", rf"^/v1/sessions/{sid}/jobs/(?P<jid>[^/]+)$", self.get_job, True),
            ("GET", rf"^/v1/sessions/{sid}/jobs/(?P<jid>[^/]+)/result$", self.get_result, True),
            ("POST", rf"^/v1/sessions/{sid}/coach$", self.coach_route, True),
            ("POST", rf"^/v1/sessions/{sid}/adapt$", self.adapt_route, True),
            ("POST", rf"^/v1/sessions/{sid}/adapt/(?P<aid>[^/]+)/decision$", self.decision_route, True),
            ("POST", rf"^/v1/sessions/{sid}/practice$", self.practice_route, True),
        ]

    # ------------------------------------------------------------- routes
    def health(self, req):
        s = self.settings
        return 200, {"status": "ok", "api_version": API_VERSION, "mode": s.mode,
                     "analysis_impl": s.analysis_impl, "coach_provider": s.coach_provider,
                     "languages": s.languages, "samples_enabled": s.allow_samples}

    def new_session(self, req):
        return 201, create_session(self.table, self.settings.session_ttl_days)

    def uploads(self, req):
        return 201, create_upload(self.storage, self.settings, req["sid"], req["body"], req["base_url"])

    def create_job(self, req):
        return 202, self.jobs.create(req["sid"], req["body"], kind="analyze")

    def get_job(self, req):
        return 200, self.jobs.get(req["sid"], req["jid"])

    def get_result(self, req):
        return 200, self.jobs.result(req["sid"], req["jid"])

    def coach_route(self, req):
        body = req["body"]
        job_id = body.get("job_id")
        result = self.jobs.result(req["sid"], job_id or "")
        return 200, self.coach.coach(req["sid"], job_id, result, body.get("language", "en"))

    def adapt_route(self, req):
        return 201, self.adapt.propose(req["sid"], req["body"])

    def decision_route(self, req):
        return 200, self.adapt.decide(req["sid"], req["aid"], req["body"])

    def practice_route(self, req):
        return 202, self.adapt.start_practice(req["sid"], req["body"])

    # ------------------------------------------------------------- dispatch
    def handle(self, method: str, path: str, headers: dict, body_text: str | None, base_url: str = "") -> tuple[int, dict]:
        """Framework-free request handling shared by Lambda and the local server."""
        try:
            headers = {k.lower(): v for k, v in (headers or {}).items()}
            for m, pattern, fn, needs_auth in self.routes:
                match = re.match(pattern, path)
                if not match:
                    continue
                if m != method:
                    continue
                req = dict(match.groupdict(), base_url=base_url, body={})
                if body_text:
                    if len(body_text.encode("utf-8")) > MAX_BODY_BYTES:
                        raise ApiError(413, "body_too_large", "The request body is too large.")
                    try:
                        req["body"] = json.loads(body_text)
                    except json.JSONDecodeError:
                        raise bad_request("invalid_json", "The request body is not valid JSON.")
                    if not isinstance(req["body"], dict):
                        raise bad_request("invalid_json", "The request body must be a JSON object.")
                if needs_auth:
                    authorize(self.table, req["sid"], headers.get("x-session-token"))
                return fn(req)
            if any(re.match(p, path) for _, p, _, _ in self.routes):
                raise ApiError(405, "method_not_allowed", f"{method} is not allowed here.")
            raise ApiError(404, "not_found", "No such endpoint.")
        except ApiError as exc:
            return exc.status, exc.body()
        except Exception:  # noqa: BLE001
            log.exception("unhandled error on %s %s", method, path)
            return 500, {"error": {"code": "internal_error", "message": "Something went wrong on the server."}}

    def handle_worker_event(self, event: dict) -> dict:
        """Entry point for the worker. Only accepts events created by the API."""
        if not isinstance(event, dict) or event.get("source") != "taalmel-api" or event.get("action") != "process_job":
            log.warning("ignored unexpected worker event")
            return {"status": "ignored"}
        sid, jid = event.get("session_id", ""), event.get("job_id", "")
        if not re.match(r"^[a-f0-9]{32}$", sid) or not re.match(r"^[a-f0-9]{32}$", jid):
            return {"status": "ignored"}
        status = self.jobs.process(sid, jid, lambda item: run_analysis_job(item, self.settings, self.storage))
        return {"status": status, "job_id": jid}


def decode_lambda_body(event: dict) -> str | None:
    body = event.get("body")
    if body and event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    return body
