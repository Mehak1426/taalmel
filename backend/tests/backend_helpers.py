"""Helpers shared by the backend tests (unique module name)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "tests" / "fixtures" / "sample"


def base_env(tmp_path, mode):
    env = {
        "TAALMEL_MODE": mode, "TAALMEL_LOCAL_DATA_DIR": str(tmp_path / "data"), "TAALMEL_COACH_PROVIDER": "template",
        "TAALMEL_ALLOW_SAMPLES": "true", "TAALMEL_ANALYSIS_IMPL": "real", "AWS_DEFAULT_REGION": "ap-south-1",
        "AWS_REGION": "ap-south-1", "AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
        "TAALMEL_BUCKET": "taalmel-test-bucket", "TAALMEL_TABLE": "taalmel-test-table",
        "TAALMEL_WORKER_FUNCTION": "taalmel-worker", "TAALMEL_MAX_JOBS_PER_SESSION": "25",
    }
    return env


class Client:
    """Tiny helper around App.handle so tests read like HTTP calls."""

    def __init__(self, app):
        self.app = app
        self.token = None
        self.sid = None

    def call(self, method, path, body=None, token=True):
        headers = {"X-Session-Token": self.token} if (token and self.token) else {}
        status, data = self.app.handle(method, path, headers, json.dumps(body) if body is not None else None,
                                       "http://testserver")
        return status, data

    def new_session(self):
        status, data = self.call("POST", "/v1/sessions")
        assert status == 201
        self.sid, self.token = data["session_id"], data["session_token"]
        return data

    def s(self, suffix):
        return f"/v1/sessions/{self.sid}{suffix}"



def read_sample(name):
    return (SAMPLES / name).read_bytes()
