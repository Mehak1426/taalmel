"""Object storage: Amazon S3 in AWS mode, a folder on disk in local mode.

Both classes have the same methods so the rest of the backend never needs to
know which one it is using.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path


class StorageError(Exception):
    pass


class S3Storage:
    def __init__(self, bucket: str, region: str | None = None, client=None):
        import boto3
        from botocore.config import Config

        self.bucket = bucket
        self.s3 = client or boto3.client("s3", region_name=region,
                                         config=Config(signature_version="s3v4", retries={"max_attempts": 3}))

    def presign_upload(self, key: str, content_type: str, max_bytes: int, expires: int, base_url: str = "") -> dict:
        """Presigned POST: S3 itself rejects files bigger than max_bytes or with
        a different Content-Type, so the size limit is enforced server-side."""
        post = self.s3.generate_presigned_post(
            Bucket=self.bucket, Key=key,
            Fields={"Content-Type": content_type},
            Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, max_bytes]],
            ExpiresIn=expires,
        )
        return {"method": "POST", "url": post["url"], "fields": post["fields"]}

    def head(self, key: str) -> dict | None:
        from botocore.exceptions import ClientError

        try:
            r = self.s3.head_object(Bucket=self.bucket, Key=key)
            return {"size": int(r["ContentLength"]), "content_type": r.get("ContentType")}
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return None
            raise

    def get_bytes(self, key: str) -> bytes:
        from botocore.exceptions import ClientError

        try:
            return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except ClientError as exc:
            raise StorageError(f"could not read {key}") from exc

    def get_json(self, key: str):
        return json.loads(self.get_bytes(key).decode("utf-8"))

    def put_json(self, key: str, data) -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, ContentType="application/json",
                           Body=json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    def download(self, key: str, dest: str) -> str:
        self.s3.download_file(self.bucket, key, dest)
        return dest

    def copy_from_file(self, src_path: str, key: str, content_type: str) -> None:
        self.s3.upload_file(src_path, self.bucket, key, ExtraArgs={"ContentType": content_type})


class LocalStorage:
    """Stores objects as files under ``root``. For laptops only."""

    def __init__(self, root: str):
        self.root = Path(root) / "objects"
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise StorageError("invalid object key")
        return p

    def presign_upload(self, key: str, content_type: str, max_bytes: int, expires: int, base_url: str = "") -> dict:
        return {"method": "POST", "url": f"{base_url}/local-upload/{key}",
                "fields": {"Content-Type": content_type, "x-max-bytes": str(max_bytes)}}

    def head(self, key: str) -> dict | None:
        p = self._path(key)
        if not p.exists():
            return None
        meta = p.with_suffix(p.suffix + ".ct")
        ct = meta.read_text() if meta.exists() else None
        return {"size": p.stat().st_size, "content_type": ct}

    def get_bytes(self, key: str) -> bytes:
        p = self._path(key)
        if not p.exists():
            raise StorageError(f"could not read {key}")
        return p.read_bytes()

    def get_json(self, key: str):
        return json.loads(self.get_bytes(key).decode("utf-8"))

    def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        if content_type:
            p.with_suffix(p.suffix + ".ct").write_text(content_type)

    def put_json(self, key: str, data) -> None:
        self.put_bytes(key, json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                       "application/json")

    def download(self, key: str, dest: str) -> str:
        shutil.copyfile(self._path(key), dest)
        return dest

    def copy_from_file(self, src_path: str, key: str, content_type: str) -> None:
        with open(src_path, "rb") as fh:
            self.put_bytes(key, fh.read(), content_type)


def make_storage(settings):
    if settings.mode == "aws":
        if not settings.bucket:
            raise RuntimeError("TAALMEL_BUCKET must be set in aws mode")
        return S3Storage(settings.bucket, settings.region)
    os.makedirs(settings.local_data_dir, exist_ok=True)
    return LocalStorage(settings.local_data_dir)
