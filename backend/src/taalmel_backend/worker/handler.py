"""AWS Lambda entry point for the analysis worker.

Invoked ONLY asynchronously by the API function with
{"action": "process_job", "source": "taalmel-api", "session_id": ..., "job_id": ...}.
It never invokes any Lambda itself (recursion guard). Async retries are set to
0 in the SAM template; the conditional queued->running update also makes a
duplicate delivery harmless.
"""
from __future__ import annotations

import logging

from ..api.handler import get_app

logging.getLogger().setLevel(logging.INFO)


def lambda_handler(event, context):
    return get_app().handle_worker_event(event)
