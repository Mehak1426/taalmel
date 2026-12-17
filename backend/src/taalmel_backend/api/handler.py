"""AWS Lambda entry point for the HTTP API (API Gateway HTTP API, payload v2).

Logging rule: we log method, route and status only. Never request bodies,
pose data, tokens or presigned URLs.
"""
from __future__ import annotations

import json
import logging

from ..app import App, decode_lambda_body

logging.getLogger().setLevel(logging.INFO)
log = logging.getLogger("taalmel.api")
_APP: App | None = None


def get_app() -> App:
    global _APP
    if _APP is None:
        _APP = App()
    return _APP


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    method = http.get("method", "GET")
    path = event.get("rawPath", "/")
    stage = event.get("requestContext", {}).get("stage")
    if stage and stage != "$default" and path.startswith(f"/{stage}/"):
        path = path[len(stage) + 1:]
    status, body = get_app().handle(method, path, event.get("headers") or {}, decode_lambda_body(event))
    log.info("%s %s -> %s", method, path.split("/sessions/")[0] + ("/sessions/..." if "/sessions/" in path else ""), status)
    return {"statusCode": status, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
            "body": json.dumps(body, ensure_ascii=False)}
