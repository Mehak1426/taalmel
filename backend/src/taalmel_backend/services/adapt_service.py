"""/adapt, /adapt/{id}/decision and /practice.

The choreography logic itself lives in taalmel_analysis.adapt (Bhavagna).
This module only loads/stores data and checks permissions.
"""
from __future__ import annotations

import re
import time
import uuid

from ..errors import bad_request, conflict, not_found
from .sessions import now_iso, session_pk

ADAPT_ID_RE = re.compile(r"^[a-f0-9]{32}$")
_LIBRARY = None


def library():
    global _LIBRARY
    if _LIBRARY is None:
        from taalmel_analysis.library import load_library

        _LIBRARY = load_library()
    return _LIBRARY


def _count(body, name):
    v = body.get(name)
    if not isinstance(v, int) or isinstance(v, bool) or v < 1:
        raise bad_request("invalid_count", f"{name} must be a whole number >= 1")
    return v


class AdaptService:
    def __init__(self, settings, storage, table, jobs, coach):
        self.settings = settings
        self.storage = storage
        self.table = table
        self.jobs = jobs
        self.coach = coach

    def propose(self, session_id: str, body: dict) -> dict:
        from taalmel_analysis.adapt import AdaptationInputError, propose_adaptation

        lang = self.coach.check_language(body.get("language", "en"))
        start, end = _count(body, "start_count"), _count(body, "end_count")
        if end - start + 1 > 16:
            raise bad_request("section_too_long", "Flag at most 16 counts at a time.")
        max_diff = body.get("max_difficulty")
        if max_diff is not None and max_diff not in (1, 2, 3):
            raise bad_request("invalid_difficulty", "max_difficulty must be 1, 2 or 3")
        job = self.jobs.record(session_id, body.get("job_id"))
        if job["status"] != "completed":
            raise conflict("job_not_completed", "Run the analysis first.")
        if job["kind"] != "analyze":
            raise bad_request("invalid_job", "Adapt a section of the original analysis, not a practice run.")
        result = self.storage.get_json(job["result_key"])
        reference = self.storage.get_json(job["inputs"]["reference_pose_key"])
        adaptation_id = uuid.uuid4().hex
        try:
            proposal = propose_adaptation(reference, result, start, end, library(), max_difficulty=max_diff,
                                          session_id=session_id, adaptation_id=adaptation_id)
        except AdaptationInputError as exc:
            raise bad_request("invalid_section", str(exc))
        proposal["explanation"] = self.coach.explain_adaptation(proposal, lang)
        key = f"sessions/{session_id}/adaptations/{adaptation_id}.json"
        self.storage.put_json(key, proposal)
        self.table.put({"pk": session_pk(session_id), "sk": f"ADAPT#{adaptation_id}", "status": "proposed",
                        "job_id": job["job_id"], "object_key": key, "created_at": now_iso(),
                        "has_selection": proposal["selected"] is not None,
                        "expires_at": int(time.time()) + self.settings.session_ttl_days * 86400})
        return proposal

    def _record(self, session_id, adaptation_id):
        if not ADAPT_ID_RE.match(adaptation_id or ""):
            raise not_found("Adaptation")
        rec = self.table.get(session_pk(session_id), f"ADAPT#{adaptation_id}")
        if not rec:
            raise not_found("Adaptation")
        return rec

    def decide(self, session_id: str, adaptation_id: str, body: dict) -> dict:
        decision = body.get("decision")
        status = {"accept": "accepted", "keep_original": "kept_original"}.get(decision)
        if not status:
            raise bad_request("invalid_decision", "decision must be 'accept' or 'keep_original'")
        rec = self._record(session_id, adaptation_id)
        if status == "accepted" and not rec.get("has_selection"):
            raise conflict("nothing_to_accept", "This proposal has no alternative move to accept.")
        rec.update(status=status, decided_at=now_iso())
        self.table.put(rec)
        proposal = self.storage.get_json(rec["object_key"])
        proposal["status"] = status
        self.storage.put_json(rec["object_key"], proposal)
        return {"adaptation_id": adaptation_id, "status": status}

    def start_practice(self, session_id: str, body: dict) -> dict:
        """Create a practice job: new rehearsal vs. the reference WITH the
        accepted move spliced in (the original reference stays unchanged)."""
        from taalmel_analysis.adapt import splice_reference

        adaptation_id = body.get("adaptation_id")
        rec = self._record(session_id, adaptation_id)
        if rec["status"] != "accepted":
            raise conflict("adaptation_not_accepted", "Accept the alternative move before practising it.")
        original = self.jobs.record(session_id, rec["job_id"])
        proposal = self.storage.get_json(rec["object_key"])
        reference = self.storage.get_json(original["inputs"]["reference_pose_key"])
        spliced = splice_reference(reference, proposal, library())
        spliced_key = f"sessions/{session_id}/uploads/reference_pose/{uuid.uuid4().hex}.json"
        self.storage.put_json(spliced_key, spliced)
        job_body = {k: v for k, v in body.items() if k != "adaptation_id"}
        if not original["inputs"].get("is_sample_data"):
            job_body.update(reference_pose_key=spliced_key,
                            reference_video_key=original["inputs"].get("reference_video_key"))
            if body.get("timing") is None and original["inputs"].get("timing"):
                job_body["timing"] = original["inputs"]["timing"]
            return self.jobs.create(session_id, job_body, kind="practice",
                                    extra_inputs={"adaptation_id": adaptation_id})
        # Sample mode: the synthetic dancer who performs the accepted move.
        return self.jobs.create(session_id, {"sample": "rehearsal_correct"}, kind="practice",
                                extra_inputs={"adaptation_id": adaptation_id, "reference_pose_key": spliced_key,
                                              "rehearsal_pose_key": self._stage_practice_sample(session_id)})

    def _stage_practice_sample(self, session_id: str) -> str:
        from pathlib import Path

        src = Path(self.settings.samples_dir) / "rehearsal_practice_alternative.pose.json"
        key = f"sessions/{session_id}/uploads/rehearsal_pose/{uuid.uuid4().hex}.json"
        self.storage.copy_from_file(str(src), key, "application/json")
        return key
