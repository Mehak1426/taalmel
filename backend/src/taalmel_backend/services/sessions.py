"""Anonymous private sessions.

A session is created without any login. The browser receives a random
``session_id`` and a secret ``session_token``. Every later request must send
the token in the ``X-Session-Token`` header. We store only a SHA-256 hash of
the token, compare it in constant time, and keep all of the session's files
under ``sessions/<session_id>/`` so one session can never read another's.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timezone

from ..errors import unauthorized

SESSION_ID_RE = re.compile(r"^[a-f0-9]{32}$")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def session_pk(session_id: str) -> str:
    return f"SESSION#{session_id}"


def create_session(table, ttl_days: int) -> dict:
    session_id = secrets.token_hex(16)
    token = secrets.token_urlsafe(32)
    expires_at = int(time.time()) + ttl_days * 86400
    table.put_new({
        "pk": session_pk(session_id), "sk": "META", "token_hash": _hash(token),
        "created_at": now_iso(), "expires_at": expires_at, "jobs_created": 0,
    })
    return {"session_id": session_id, "session_token": token,
            "expires_at": datetime.fromtimestamp(expires_at, timezone.utc).isoformat(timespec="seconds")}


def authorize(table, session_id: str, token: str | None) -> dict:
    """Return the session record or raise 401. Never says which part was wrong."""
    if not session_id or not SESSION_ID_RE.match(session_id) or not token:
        raise unauthorized()
    item = table.get(session_pk(session_id), "META")
    if not item or not hmac.compare_digest(item.get("token_hash", ""), _hash(token)):
        raise unauthorized()
    if int(item.get("expires_at", 0)) < time.time():
        raise unauthorized()
    return item
