"""Coaching text: Amazon Bedrock when available, fixed templates otherwise.

Honesty rules built into the code:
* The model only receives structured findings (counts, joint, direction,
  lag). No video, no images, no pose coordinates.
* The model's answer is validated: valid JSON, only counts that exist in the
  findings, short texts, and (for Hindi) actually written in Devanagari. If
  anything is off we use the templates and say so in ``fallback_reason``.
* ``source`` is always truthful: "bedrock" only if Bedrock wrote the words.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

from ..errors import bad_request
from .sessions import session_pk

log = logging.getLogger("taalmel.coach")
MAX_NOTES = 10
MAX_NOTE_CHARS = 400
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
TAMIL = re.compile(r"[\u0B80-\u0BFF]")


class CoachProviderError(Exception):
    """Bedrock could not be used. ``code`` is safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------
class Templates:
    def __init__(self, coaching_dir: str):
        self.dir = Path(coaching_dir)
        self._cache: dict[str, dict] = {}
        self.prompt = self._load_prompt()

    def get(self, lang: str) -> dict:
        if lang not in self._cache:
            path = self.dir / f"templates.{lang}.json"
            if not path.exists():
                raise bad_request("unsupported_language", f"No coaching templates for language '{lang}'.")
            self._cache[lang] = json.loads(path.read_text(encoding="utf-8"))
        return self._cache[lang]

    def _load_prompt(self) -> dict:
        text = (self.dir / "prompt.md").read_text(encoding="utf-8")
        parts = re.split(r"^## (system|user)\s*$", text, flags=re.M)
        out = {}
        for i in range(1, len(parts) - 1, 2):
            out[parts[i]] = parts[i + 1].strip()
        if "system" not in out or "user" not in out:
            raise RuntimeError("contracts/coaching/prompt.md must have '## system' and '## user' sections")
        return out


def _side(joint: str) -> str:
    return "left" if joint.startswith("left") else "right"


def findings_from_analysis(result: dict) -> dict:
    """The compact, structured facts we allow the coach to talk about."""
    counts = []
    for c in result.get("counts", []):
        if c.get("low_confidence"):
            counts.append({"count": c["count"], "low_confidence": True})
            continue
        issues = []
        for i in c.get("issues", []):
            if i["type"] == "posture":
                issues.append({"type": "posture", "body_part": i["learner_joint"].replace("_", " "),
                               "direction": i["direction"], "size": "large" if i["diff_deg"] >= 45 else "small"})
            else:
                issues.append({"type": "timing", "direction": i["direction"], "lag_ms": int(abs(i["lag_ms"]))})
        if issues:
            counts.append({"count": c["count"], "issues": issues})
    s = result.get("summary", {})
    return {
        "posture_score": s.get("posture_score"), "timing_score": s.get("timing_score"),
        "mirrored": bool(result.get("mirror", {}).get("detected")),
        "timing_available": bool(result.get("timing_basis", {}).get("timing_available")),
        "counts": counts,
    }


def template_coaching(result: dict, lang: str, t: dict) -> dict:
    notes = []
    ranked = []
    for c in result.get("counts", []):
        if c.get("low_confidence"):
            continue
        weight = sum(i.get("diff_deg", 0) for i in c["issues"] if i["type"] == "posture") + \
            sum(abs(i.get("lag_ms", 0)) / 10 for i in c["issues"] if i["type"] == "timing")
        if c["issues"]:
            ranked.append((weight, c))
    ranked.sort(key=lambda x: -x[0])
    for _, c in sorted(ranked[:MAX_NOTES], key=lambda x: x[1]["count"]):
        parts = []
        for i in c["issues"]:
            if i["type"] == "posture":
                side = _side(i["learner_joint"])
                parts.append(t["directions"][i["direction"]].format(
                    side=t["sides"][side], side_f=t["sides_feminine"][side], side_o=t["sides_oblique"][side]))
            else:
                parts.append(t["timing"][i["direction"]].format(ms=int(abs(i["lag_ms"]))))
        notes.append({"count": c["count"], "text": t["count_prefix"].format(count=c["count"]) + " ".join(parts)})
    low = [c["count"] for c in result.get("counts", []) if c.get("low_confidence")]
    if low:
        first = low[0]
        notes.append({"count": first, "text": t["count_prefix"].format(count=first) + t["low_confidence"]})
        notes.sort(key=lambda n: n["count"])

    s = result.get("summary", {})
    posture = s.get("posture_score")
    if posture is None:
        summary = t["summary"]["no_score"]
    else:
        timing = s.get("timing_score")
        timing_part = t["timing_part"].format(timing=round(timing)) if timing is not None else ""
        focus = [str(c["count"]) for _, c in sorted(ranked[:3], key=lambda x: x[1]["count"])]
        level = "great" if posture >= 90 and (timing is None or timing >= 80) else ("good" if posture >= 70 else "work")
        if level != "great" and not focus:
            level = "great"
        summary = t["summary"][level].format(posture=round(posture), timing_part=timing_part,
                                             focus_counts=", ".join(focus))
        if not ranked:
            summary += " " + t["no_issues"]
    if result.get("mirror", {}).get("detected"):
        summary += " " + t["mirror_note"]
    tb = result.get("timing_basis", {})
    if not tb.get("timing_available") and tb.get("reason"):
        summary += " " + t["timing_unavailable_note"].format(reason=tb["reason"])
    return {"summary": summary, "notes": notes}


# ---------------------------------------------------------------------------
# Bedrock
# ---------------------------------------------------------------------------
class BedrockProvider:
    """Calls the Bedrock Converse API. Model id comes from configuration."""

    def __init__(self, model_id: str, region: str | None, client=None):
        if not model_id:
            raise CoachProviderError("bedrock_not_configured", "TAALMEL_BEDROCK_MODEL_ID is not set")
        self.model_id = model_id
        if client is None:
            import boto3
            from botocore.config import Config

            client = boto3.client("bedrock-runtime", region_name=region,
                                  config=Config(read_timeout=25, connect_timeout=5, retries={"max_attempts": 2}))
        self.client = client

    def complete(self, system: str, user: str, max_tokens: int = 600) -> str:
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            r = self.client.converse(
                modelId=self.model_id,
                system=[{"text": system}],
                messages=[{"role": "user", "content": [{"text": user}]}],
                inferenceConfig={"maxTokens": max_tokens, "temperature": 0.2},
            )
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "ClientError")
            mapping = {"AccessDeniedException": "bedrock_access_denied", "ThrottlingException": "bedrock_throttled",
                       "ValidationException": "bedrock_invalid_request", "ResourceNotFoundException": "bedrock_model_not_found",
                       "ModelTimeoutException": "bedrock_timeout", "ServiceUnavailableException": "bedrock_unavailable"}
            raise CoachProviderError(mapping.get(code, "bedrock_error"), code) from exc
        except BotoCoreError as exc:  # timeouts, connection errors
            raise CoachProviderError("bedrock_unreachable", type(exc).__name__) from exc
        try:
            blocks = r["output"]["message"]["content"]
            return "".join(b.get("text", "") for b in blocks)
        except (KeyError, TypeError) as exc:
            raise CoachProviderError("bedrock_bad_response", "unexpected response shape") from exc


def parse_model_json(text: str, allowed_counts: set[int], lang: str) -> dict:
    """Validate the model's answer. Raise CoachProviderError if unusable."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise CoachProviderError("bedrock_malformed_output", "no JSON object in the answer")
    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError as exc:
        raise CoachProviderError("bedrock_malformed_output", "answer was not valid JSON") from exc
    summary = data.get("summary")
    notes = data.get("notes")
    if not isinstance(summary, str) or not summary.strip() or not isinstance(notes, list):
        raise CoachProviderError("bedrock_malformed_output", "missing summary or notes")
    clean, seen = [], set()
    for n in notes[:MAX_NOTES]:
        if not isinstance(n, dict) or not isinstance(n.get("count"), int) or not isinstance(n.get("text"), str):
            raise CoachProviderError("bedrock_malformed_output", "a note has the wrong shape")
        if n["count"] not in allowed_counts:
            raise CoachProviderError("bedrock_invented_count", f"note for count {n['count']} not in the findings")
        if n["count"] in seen or not n["text"].strip():
            continue
        seen.add(n["count"])
        clean.append({"count": n["count"], "text": n["text"].strip()[:MAX_NOTE_CHARS]})
    joined = summary + " ".join(n["text"] for n in clean)
    if lang == "hi" and not DEVANAGARI.search(joined):
        raise CoachProviderError("bedrock_wrong_language", "answer was not in Hindi")
    if lang == "ta" and not TAMIL.search(joined):
        raise CoachProviderError("bedrock_wrong_language", "answer was not in Tamil")
    return {"summary": summary.strip()[:600], "notes": sorted(clean, key=lambda n: n["count"])}


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class CoachService:
    def __init__(self, settings, table, templates: Templates, provider=None):
        self.settings = settings
        self.table = table
        self.templates = templates
        self.provider = provider

    def check_language(self, lang) -> str:
        if lang not in self.settings.languages:
            raise bad_request("unsupported_language",
                              f"language must be one of {self.settings.languages}", supported=self.settings.languages)
        return lang

    @staticmethod
    def _version(result: dict) -> str:
        raw = json.dumps({k: result.get(k) for k in ("job_id", "created_at", "summary")}, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()[:12]

    def coach(self, session_id: str, job_id: str, result: dict, lang: str) -> dict:
        self.check_language(lang)
        version = self._version(result)
        sk = f"COACH#{job_id}#{lang}#{version}"
        cached = self.table.get(session_pk(session_id), sk)
        if cached:
            out = cached["coaching"]
            out["cached"] = True
            return out
        t = self.templates.get(lang)
        out = {"schema_version": "taalmel.coaching.v1", "job_id": job_id, "language": lang,
               "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "cached": False,
               "model_id": None, "fallback_reason": None}
        findings = findings_from_analysis(result)
        allowed = {c["count"] for c in findings["counts"]}
        use_bedrock = self.settings.coach_provider == "bedrock"
        if use_bedrock and not allowed:
            # Nothing to explain: no need to spend a model call.
            out.update(source="template", **template_coaching(result, lang, t))
        elif use_bedrock:
            try:
                provider = self.provider or BedrockProvider(self.settings.bedrock_model_id, self.settings.region)
                self.provider = provider
                system = self.templates.prompt["system"].replace("{language_name}", t["language_name"])
                user = (self.templates.prompt["user"].replace("{language_name}", t["language_name"])
                        .replace("{data}", json.dumps(findings, ensure_ascii=False)))
                answer = parse_model_json(provider.complete(system, user), allowed, lang)
                out.update(source="bedrock", model_id=provider.model_id, **answer)
            except CoachProviderError as exc:
                log.warning("Bedrock coaching fell back to templates: %s (%s)", exc.code, exc)
                out.update(source="template", fallback_reason=exc.code, **template_coaching(result, lang, t))
        else:
            out.update(source="template", fallback_reason="bedrock_disabled", **template_coaching(result, lang, t))
        self.table.put({"pk": session_pk(session_id), "sk": sk, "coaching": out,
                        "expires_at": int(datetime.now(timezone.utc).timestamp()) + self.settings.session_ttl_days * 86400})
        return out

    def explain_adaptation(self, adaptation: dict, lang: str) -> dict:
        """Explain the chosen move. The step-by-step lines come from the
        curated library (never from the model); Bedrock may only rephrase the
        short 'why' summary, and falls back to the template on any problem."""
        self.check_language(lang)
        t = self.templates.get(lang)["adaptation"]
        seg = adaptation["segment"]
        sel = adaptation.get("selected")
        if not sel:
            return {"language": lang, "source": "template",
                    "summary": t["no_match"].format(reason=adaptation.get("no_match_reason") or ""), "steps": []}
        name = sel["name"].get(lang) or sel["name"]["en"]
        reasons = [t["reasons"]["no_turn"], t["reasons"]["easier"].format(difficulty=sel["difficulty"])]
        if sel.get("focus") == seg["features"].get("focus"):
            reasons.append(t["reasons"]["same_focus"])
        if sel.get("continuity", {}).get("passes"):
            reasons.append(t["reasons"]["smooth"])
        joined = (", ".join(reasons[:-1]) + f" {t['and']} " + reasons[-1]) if len(reasons) > 1 else reasons[0]
        summary = " ".join([
            t["intro"].format(move_name=name, start=seg["start_count"], end=seg["end_count"], counts=seg["counts"]),
            t["why"].format(reasons=joined), t["optional"]])
        steps = sel["coaching"].get(lang) or sel["coaching"]["en"]
        out = {"language": lang, "source": "template", "summary": summary, "fallback_reason": None,
               "steps": [{"count": seg["start_count"] + i, "text": s} for i, s in enumerate(steps)]}
        if self.settings.coach_provider == "bedrock":
            try:
                provider = self.provider or BedrockProvider(self.settings.bedrock_model_id, self.settings.region)
                self.provider = provider
                lang_name = self.templates.get(lang)["language_name"]
                system = ("You are TaalMel, a kind dance coach. Rewrite the given facts as two short, encouraging "
                          f"sentences in {lang_name}. Do not add any new facts, moves or numbers. Reply with the "
                          "sentences only.")
                facts = json.dumps({"move": name, "counts": f"{seg['start_count']}-{seg['end_count']}",
                                    "facts": summary}, ensure_ascii=False)
                text = provider.complete(system, f"DATA\n{facts}\nEND DATA", max_tokens=200).strip()
                if not text or len(text) > 600 or (lang == "hi" and not DEVANAGARI.search(text)):
                    raise CoachProviderError("bedrock_malformed_output", "unusable explanation")
                out.update(summary=text, source="bedrock", model_id=provider.model_id)
            except CoachProviderError as exc:
                out["fallback_reason"] = exc.code
        else:
            out["fallback_reason"] = "bedrock_disabled"
        return out
