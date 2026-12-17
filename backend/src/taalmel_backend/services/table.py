"""Key-value records (sessions, jobs, adaptations, coaching cache).

AWS mode uses one DynamoDB table with a partition key ``pk`` and sort key
``sk``. Local mode keeps the same records in a JSON file. Both support the
two conditional writes the job pipeline relies on:

* ``put_new``            create only if the record does not exist yet
* ``update_if``          change fields only if a field still has the expected
                         value (used for queued -> running, so a duplicate
                         worker event cannot run the same job twice)
"""
from __future__ import annotations

import json
import os
import threading
from decimal import Decimal
from pathlib import Path


class ConditionFailed(Exception):
    """The conditional write did not happen because the condition was false."""


def _to_ddb(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_ddb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_ddb(v) for v in value]
    return value


def _from_ddb(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _from_ddb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_ddb(v) for v in value]
    return value


class DynamoTable:
    def __init__(self, name: str, region: str | None = None, resource=None):
        import boto3

        self.table = (resource or boto3.resource("dynamodb", region_name=region)).Table(name)

    def get(self, pk: str, sk: str) -> dict | None:
        r = self.table.get_item(Key={"pk": pk, "sk": sk}, ConsistentRead=True)
        return _from_ddb(r["Item"]) if "Item" in r else None

    def put(self, item: dict) -> None:
        self.table.put_item(Item=_to_ddb(item))

    def put_new(self, item: dict) -> None:
        from botocore.exceptions import ClientError

        try:
            self.table.put_item(Item=_to_ddb(item), ConditionExpression="attribute_not_exists(pk)")
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConditionFailed() from exc
            raise

    def update_if(self, pk: str, sk: str, field: str, expected, updates: dict) -> dict:
        from botocore.exceptions import ClientError

        names = {"#c": field}
        values = {":expected": _to_ddb(expected)}
        sets = []
        for i, (k, v) in enumerate(updates.items()):
            names[f"#f{i}"] = k
            values[f":v{i}"] = _to_ddb(v)
            sets.append(f"#f{i} = :v{i}")
        try:
            r = self.table.update_item(
                Key={"pk": pk, "sk": sk}, UpdateExpression="SET " + ", ".join(sets),
                ConditionExpression="attribute_exists(pk) AND #c = :expected",
                ExpressionAttributeNames=names, ExpressionAttributeValues=values, ReturnValues="ALL_NEW")
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConditionFailed() from exc
            raise
        return _from_ddb(r["Attributes"])

    def increment_below(self, pk: str, sk: str, field: str, limit: int) -> int:
        """Atomically add 1 to ``field`` unless it already reached ``limit``."""
        from botocore.exceptions import ClientError

        try:
            r = self.table.update_item(
                Key={"pk": pk, "sk": sk}, UpdateExpression="ADD #f :one",
                ConditionExpression="attribute_exists(pk) AND (attribute_not_exists(#f) OR #f < :limit)",
                ExpressionAttributeNames={"#f": field},
                ExpressionAttributeValues={":one": 1, ":limit": limit}, ReturnValues="UPDATED_NEW")
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConditionFailed() from exc
            raise
        return int(r["Attributes"][field])


class LocalTable:
    """A tiny JSON-file table with the same behaviour. Thread-safe within one process."""

    def __init__(self, root: str):
        self.path = Path(root) / "table.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        if not self.path.exists():
            self.path.write_text("{}")

    def _read(self) -> dict:
        return json.loads(self.path.read_text() or "{}")

    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp, self.path)

    @staticmethod
    def _k(pk, sk):
        return f"{pk}|{sk}"

    def get(self, pk, sk):
        with self._lock:
            return self._read().get(self._k(pk, sk))

    def put(self, item):
        with self._lock:
            d = self._read()
            d[self._k(item["pk"], item["sk"])] = item
            self._write(d)

    def put_new(self, item):
        with self._lock:
            d = self._read()
            k = self._k(item["pk"], item["sk"])
            if k in d:
                raise ConditionFailed()
            d[k] = item
            self._write(d)

    def update_if(self, pk, sk, field, expected, updates):
        with self._lock:
            d = self._read()
            k = self._k(pk, sk)
            if k not in d or d[k].get(field) != expected:
                raise ConditionFailed()
            d[k].update(updates)
            self._write(d)
            return dict(d[k])

    def increment_below(self, pk, sk, field, limit):
        with self._lock:
            d = self._read()
            k = self._k(pk, sk)
            if k not in d or d[k].get(field, 0) >= limit:
                raise ConditionFailed()
            d[k][field] = d[k].get(field, 0) + 1
            self._write(d)
            return d[k][field]


def make_table(settings):
    if settings.mode == "aws":
        if not settings.table:
            raise RuntimeError("TAALMEL_TABLE must be set in aws mode")
        return DynamoTable(settings.table, settings.region)
    return LocalTable(settings.local_data_dir)
