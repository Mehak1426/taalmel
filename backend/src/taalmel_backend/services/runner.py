"""What the worker actually does for one job: load poses, try automatic music
sync, then call the analysis engine (Bhavagna's module, unchanged)."""
from __future__ import annotations

import logging
import os
import tempfile

from ..errors import ApiError

log = logging.getLogger("taalmel.runner")


def _engine(settings):
    if settings.analysis_impl == "stub":
        from taalmel_analysis import stub

        return stub.analyze
    from taalmel_analysis.compare import analyze

    return analyze


def run_analysis_job(item: dict, settings, storage) -> dict:
    from taalmel_analysis.audio import AudioUnavailable, analyse_audio_pair
    from taalmel_analysis.pose_io import PoseFormatError

    inputs = item["inputs"]
    session_id = item["pk"].split("#", 1)[1]
    try:
        reference = storage.get_json(inputs["reference_pose_key"])
        rehearsal = storage.get_json(inputs["rehearsal_pose_key"])
    except Exception as exc:  # noqa: BLE001
        raise ApiError(400, "pose_unreadable", "A pose file could not be read as JSON.") from exc

    timing = dict(inputs.get("timing") or {})
    if timing:
        timing["method"] = "manual"
        timing["offset_method"] = "manual" if "rehearsal_offset_sec" in timing else None
    audio = {"attempted": False, "status": "skipped", "reason": "No videos were uploaded with this job."}

    ref_video, reh_video = inputs.get("reference_video_key"), inputs.get("rehearsal_video_key")
    if ref_video and reh_video:
        audio["attempted"] = True
        with tempfile.TemporaryDirectory(prefix="taalmel-") as tmp:
            try:
                a = storage.download(ref_video, os.path.join(tmp, "ref" + os.path.splitext(ref_video)[1]))
                b = storage.download(reh_video, os.path.join(tmp, "reh" + os.path.splitext(reh_video)[1]))
                found = analyse_audio_pair(a, b)
                timing = {"beat_times_sec": [float(x) for x in found["beat_times"]], "bpm": found["bpm"],
                          "method": "audio", "rehearsal_offset_sec": found["rehearsal_offset_sec"],
                          "offset_method": "audio"}
                audio = {"attempted": True, "status": "ok", "reason": None,
                         "offset_confidence": round(found["offset_confidence"], 3)}
            except AudioUnavailable as exc:
                audio = {"attempted": True, "status": "failed", "reason": str(exc)}
                log.info("audio sync unavailable for job %s: %s", item["job_id"], exc)

    try:
        result = _engine(settings)(reference, rehearsal, timing, job_id=item["job_id"], session_id=session_id,
                                  kind=item["kind"], is_sample_data=bool(inputs.get("is_sample_data")))
    except PoseFormatError as exc:
        raise ApiError(400, "pose_format_error", f"A pose file is not in the expected format: {exc}") from exc
    except ValueError as exc:
        raise ApiError(400, "analysis_input_error", str(exc)) from exc
    result["audio_sync"] = audio
    if audio["status"] == "failed":
        result.setdefault("warnings", []).append(f"Automatic music sync failed: {audio['reason']}")
    if inputs.get("adaptation_id"):
        result["adaptation_id"] = inputs["adaptation_id"]
    return result
