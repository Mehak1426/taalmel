"""Run the whole backend on your laptop, with no AWS account.

    cd backend
    python -m taalmel_backend.local_server          # http://localhost:8787

* Same code paths as Lambda (App.handle), so what works here works in AWS.
* Files go to .local-data/ in the repository root (git-ignored).
* The worker runs in a background thread instead of a second Lambda.
* Uploads use /local-upload/<key>, which imitates an S3 presigned POST,
  including the size and content-type checks.
* Coaching uses the templates unless you set TAALMEL_COACH_PROVIDER=bedrock
  (then your own AWS credentials and Bedrock access are needed).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import REPO_ROOT


def load_env_file(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines). Real environment wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def make_handler(app, allowed_origins: list[str]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "TaalMelLocal/0.1"

        def log_message(self, fmt, *args):  # quieter, and never logs bodies
            logging.getLogger("taalmel.local").info("%s %s", self.command, self.path.split("?")[0])

        def _cors(self):
            origin = self.headers.get("Origin")
            if origin and (origin in allowed_origins or "*" in allowed_origins):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Session-Token")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

        def _send(self, status: int, body: dict):
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.end_headers()

        def _read_body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def _base_url(self) -> str:
            return f"http://{self.headers.get('Host', 'localhost:8787')}"

        def do_GET(self):
            status, body = app.handle("GET", self.path.split("?")[0], dict(self.headers), None, self._base_url())
            self._send(status, body)

        def do_POST(self):
            path = self.path.split("?")[0]
            if path.startswith("/local-upload/"):
                return self._local_upload(path[len("/local-upload/"):])
            raw = self._read_body()
            status, body = app.handle("POST", path, dict(self.headers), raw.decode("utf-8") if raw else None,
                                      self._base_url())
            self._send(status, body)

        def _local_upload(self, key: str):
            """Imitates S3 presigned POST: multipart form with fields + 'file'."""
            ctype = self.headers.get("Content-Type", "")
            length = int(self.headers.get("Content-Length") or 0)
            if "multipart/form-data" not in ctype:
                return self._send(400, {"error": {"code": "invalid_upload", "message": "Expected multipart/form-data."}})
            if length > app.settings.max_video_bytes + 1024 * 1024:
                return self._send(400, {"error": {"code": "file_too_large", "message": "File too large."}})
            raw = self._read_body()
            msg = BytesParser(policy=email_policy).parsebytes(
                f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode() + raw)
            fields, file_bytes = {}, None
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                if name == "file":
                    file_bytes = part.get_payload(decode=True)
                elif name:
                    fields[name] = part.get_content().strip() if part.get_content_type().startswith("text") else \
                        (part.get_payload(decode=True) or b"").decode()
            if file_bytes is None:
                return self._send(400, {"error": {"code": "invalid_upload", "message": "Missing 'file' field."}})
            max_bytes = int(fields.get("x-max-bytes", "0") or 0)
            if not file_bytes or (max_bytes and len(file_bytes) > max_bytes):
                return self._send(400, {"error": {"code": "file_too_large", "message": "File is empty or too large."}})
            try:
                app.storage.put_bytes(key, file_bytes, fields.get("Content-Type"))
            except Exception:  # noqa: BLE001
                return self._send(400, {"error": {"code": "invalid_upload", "message": "Invalid upload key."}})
            self.send_response(204)
            self._cors()
            self.end_headers()

    return Handler


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Run the TaalMel backend locally (no AWS needed).")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("TAALMEL_LOCAL_PORT", "8787")))
    args = ap.parse_args(argv)
    load_env_file(REPO_ROOT / "backend" / ".env")
    os.environ.setdefault("TAALMEL_MODE", "local")
    if os.environ["TAALMEL_MODE"] != "local":
        raise SystemExit("local_server only runs with TAALMEL_MODE=local")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        import taalmel_analysis  # noqa: F401
    except ImportError:
        # Not installed with `pip install -e ../analysis`? Use the repo copy.
        import sys

        sys.path.insert(0, str(REPO_ROOT / "analysis" / "src"))
        print("Note: using analysis/src from the repository (run `pip install -e ../analysis` to silence this).")
    from .app import App

    app = App()
    origins = [o.strip() for o in app.settings.allowed_origin.split(",") if o.strip()]
    origins += ["http://localhost:5173", "http://127.0.0.1:5173"]
    httpd = ThreadingHTTPServer((args.host, args.port), make_handler(app, origins))
    print(f"TaalMel local backend on http://{args.host}:{args.port}  (data: {app.settings.local_data_dir})")
    print(f"Health check: http://{args.host}:{args.port}/v1/health   Stop with Ctrl+C")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
