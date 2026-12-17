"""Coaching: templates, caching, and every Bedrock failure path. Bedrock is
replaced by small fake clients here; a REAL Bedrock call is tested only by
scripts/bedrock_smoke_test.py with your own AWS credentials."""
import json

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError
from backend_helpers import Client

from taalmel_backend.services.coach import BedrockProvider, CoachProviderError, parse_model_json


def run_job(c, sample="rehearsal_wrong_arm"):
    return c.call("POST", c.s("/jobs"), {"sample": sample})[1]["job_id"]


class FakeConverse:
    def __init__(self, text=None, error=None):
        self.text, self.error, self.calls = text, error, []

    def converse(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        return {"output": {"message": {"content": [{"text": self.text}]}}}


def bedrock_app(local_app, fake):
    object.__setattr__(local_app.settings, "coach_provider", "bedrock")
    local_app.coach.provider = BedrockProvider("test-model-id", "ap-south-1", client=fake)
    return local_app


@pytest.mark.parametrize("lang,marker", [("en", "Count 10"), ("hi", "गिनती 10")])
def test_template_coaching(client, lang, marker):
    jid = run_job(client)
    status, out = client.call("POST", client.s("/coach"), {"job_id": jid, "language": lang})
    assert status == 200 and out["source"] == "template" and out["language"] == lang
    assert out["fallback_reason"] == "bedrock_disabled"
    assert any(marker in n["text"] for n in out["notes"])
    assert out["notes"] and all(len(n["text"]) <= 400 for n in out["notes"])


def test_mirrored_learner_hears_about_their_own_side(client):
    jid = run_job(client, "rehearsal_mirrored")
    out = client.call("POST", client.s("/coach"), {"job_id": jid, "language": "en"})[1]
    assert "mirror" in out["summary"].lower()


def test_low_visibility_is_explained_not_scored(client):
    jid = run_job(client, "rehearsal_low_visibility")
    out = client.call("POST", client.s("/coach"), {"job_id": jid, "language": "en"})[1]
    assert any("wasn't clearly visible" in n["text"] for n in out["notes"])


def test_coaching_is_cached(client):
    jid = run_job(client)
    first = client.call("POST", client.s("/coach"), {"job_id": jid, "language": "en"})[1]
    second = client.call("POST", client.s("/coach"), {"job_id": jid, "language": "en"})[1]
    assert first["cached"] is False and second["cached"] is True
    assert first["notes"] == second["notes"]


def test_unsupported_language(client):
    jid = run_job(client)
    for lang in ("ta", "fr"):
        status, body = client.call("POST", client.s("/coach"), {"job_id": jid, "language": lang})
        assert status == 400 and body["error"]["code"] == "unsupported_language"


def test_bedrock_success_is_labelled_bedrock(local_app):
    answer = json.dumps({"summary": "Nice work!", "notes": [{"count": 10, "text": "Lift your left arm higher."}]})
    fake = FakeConverse(text=answer)
    c = Client(bedrock_app(local_app, fake))
    c.new_session()
    out = c.call("POST", c.s("/coach"), {"job_id": run_job(c), "language": "en"})[1]
    assert out["source"] == "bedrock" and out["model_id"] == "test-model-id"
    sent = fake.calls[0]
    assert sent["inferenceConfig"]["maxTokens"] <= 600
    text = sent["messages"][0]["content"][0]["text"]
    assert "landmarks" not in text and "frames" not in text, "never send pose data to the model"


@pytest.mark.parametrize("answer,reason", [
    ("Sorry, I can't help.", "bedrock_malformed_output"),
    ('{"summary": "ok", "notes": [{"count": 99, "text": "made up"}]}', "bedrock_invented_count"),
    ('{"summary": "ok"}', "bedrock_malformed_output"),
])
def test_bad_model_output_falls_back_to_templates(local_app, answer, reason):
    c = Client(bedrock_app(local_app, FakeConverse(text=answer)))
    c.new_session()
    out = c.call("POST", c.s("/coach"), {"job_id": run_job(c), "language": "en"})[1]
    assert out["source"] == "template" and out["fallback_reason"] == reason


def test_hindi_request_answered_in_english_falls_back(local_app):
    answer = json.dumps({"summary": "Good job", "notes": [{"count": 10, "text": "Lift your arm."}]})
    c = Client(bedrock_app(local_app, FakeConverse(text=answer)))
    c.new_session()
    out = c.call("POST", c.s("/coach"), {"job_id": run_job(c), "language": "hi"})[1]
    assert out["source"] == "template" and out["fallback_reason"] == "bedrock_wrong_language"


@pytest.mark.parametrize("error,code", [
    (ClientError({"Error": {"Code": "AccessDeniedException", "Message": "no"}}, "Converse"), "bedrock_access_denied"),
    (ClientError({"Error": {"Code": "ThrottlingException", "Message": "slow"}}, "Converse"), "bedrock_throttled"),
    (ClientError({"Error": {"Code": "ResourceNotFoundException", "Message": "?"}}, "Converse"), "bedrock_model_not_found"),
    (ReadTimeoutError(endpoint_url="https://bedrock"), "bedrock_unreachable"),
])
def test_bedrock_errors_fall_back(local_app, error, code):
    c = Client(bedrock_app(local_app, FakeConverse(error=error)))
    c.new_session()
    status, out = c.call("POST", c.s("/coach"), {"job_id": run_job(c), "language": "en"})
    assert status == 200 and out["source"] == "template" and out["fallback_reason"] == code


def test_missing_model_id_is_a_clear_error():
    with pytest.raises(CoachProviderError) as exc:
        BedrockProvider("", "ap-south-1", client=object())
    assert exc.value.code == "bedrock_not_configured"


def test_parse_model_json_strips_code_fences():
    text = '```json\n{"summary": "Hi", "notes": [{"count": 3, "text": "Arm up"}]}\n```'
    assert parse_model_json(text, {3}, "en")["notes"][0]["count"] == 3


def test_adaptation_explanation_steps_come_from_library_not_model(local_app):
    fake = FakeConverse(text="बहुत अच्छा! यह आसान स्टेप आज़माएँ।")
    c = Client(bedrock_app(local_app, fake))
    c.new_session()
    jid = run_job(c, "rehearsal_correct")
    prop = c.call("POST", c.s("/adapt"), {"job_id": jid, "start_count": 17, "end_count": 20, "language": "hi"})[1]
    exp = prop["explanation"]
    assert exp["source"] == "bedrock"
    lib_steps = prop["selected"]["coaching"]["hi"]
    assert [s["text"] for s in exp["steps"]] == lib_steps
