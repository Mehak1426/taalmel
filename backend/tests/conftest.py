import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "analysis" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from backend_helpers import Client, base_env  # noqa: E402,F401


@pytest.fixture
def local_app(tmp_path, monkeypatch):
    for k, v in base_env(tmp_path, "local").items():
        monkeypatch.setenv(k, v)
    from taalmel_backend.app import App, InlineInvoker

    app = App(invoker=InlineInvoker())
    return app


@pytest.fixture
def client(local_app):
    c = Client(local_app)
    c.new_session()
    return c


@pytest.fixture
def aws_app(tmp_path, monkeypatch):
    for k, v in base_env(tmp_path, "aws").items():
        monkeypatch.setenv(k, v)
    from moto import mock_aws

    with mock_aws():
        import boto3

        boto3.client("s3", region_name="ap-south-1").create_bucket(
            Bucket="taalmel-test-bucket", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        boto3.client("dynamodb", region_name="ap-south-1").create_table(
            TableName="taalmel-test-table", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
        from taalmel_backend.app import App, InlineInvoker

        yield App(invoker=InlineInvoker())
