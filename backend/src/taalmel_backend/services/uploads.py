"""Upload URLs and object-key ownership checks."""
from __future__ import annotations

import re
import uuid

from ..errors import bad_request

UPLOAD_KINDS = {
    "reference_video": {"types": {"video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov"}, "limit": "video"},
    "rehearsal_video": {"types": {"video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov"}, "limit": "video"},
    "reference_pose": {"types": {"application/json": ".json"}, "limit": "pose"},
    "rehearsal_pose": {"types": {"application/json": ".json"}, "limit": "pose"},
}
KEY_RE = re.compile(r"^sessions/[a-f0-9]{32}/uploads/(reference_video|rehearsal_video|reference_pose|rehearsal_pose)/[a-f0-9]{32}\.(mp4|webm|mov|json)$")


def limit_for(kind: str, settings) -> int:
    return settings.max_video_bytes if UPLOAD_KINDS[kind]["limit"] == "video" else settings.max_pose_bytes


def create_upload(storage, settings, session_id: str, body: dict, base_url: str) -> dict:
    kind = body.get("kind")
    if kind not in UPLOAD_KINDS:
        raise bad_request("invalid_kind", f"kind must be one of {sorted(UPLOAD_KINDS)}")
    content_type = (body.get("content_type") or "").split(";")[0].strip().lower()
    types = UPLOAD_KINDS[kind]["types"]
    if content_type not in types:
        raise bad_request("unsupported_file_type", f"{kind} must be one of: {', '.join(sorted(types))}",
                          allowed=sorted(types))
    limit = limit_for(kind, settings)
    size = body.get("size_bytes")
    if not isinstance(size, int) or size <= 0:
        raise bad_request("invalid_size", "size_bytes must be a positive whole number")
    if size > limit:
        raise bad_request("file_too_large", f"The file is larger than the {limit // (1024 * 1024)} MB limit.",
                          max_bytes=limit)
    key = f"sessions/{session_id}/uploads/{kind}/{uuid.uuid4().hex}{types[content_type]}"
    upload = storage.presign_upload(key, content_type, limit, settings.presign_expiry_sec, base_url)
    return {"object_key": key, "upload": upload, "expires_in_sec": settings.presign_expiry_sec, "max_bytes": limit}


def check_owned_key(storage, settings, session_id: str, key, expected_kind: str, required: bool = True) -> str | None:
    """The key must belong to THIS session, be the right kind, exist, and be
    within the size limit. Otherwise a 400 is raised."""
    if key in (None, ""):
        if required:
            raise bad_request("missing_field", f"{expected_kind}_key is required")
        return None
    if not isinstance(key, str) or not KEY_RE.match(key):
        raise bad_request("invalid_object_key", f"{expected_kind}_key is not a valid upload key")
    if not key.startswith(f"sessions/{session_id}/uploads/{expected_kind}/"):
        # Deliberately the same wording as a missing file: no hint about other sessions.
        raise bad_request("object_not_found", f"{expected_kind} upload was not found for this session")
    head = storage.head(key)
    if head is None:
        raise bad_request("object_not_found", f"{expected_kind} upload was not found for this session")
    if head["size"] > limit_for(expected_kind, settings):
        raise bad_request("file_too_large", f"{expected_kind} is larger than the allowed size")
    return key
