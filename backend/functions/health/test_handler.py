"""TDD red-first: written BEFORE handler.py exists (todo.md Steps 6 + 9).
Verifies the Step 8 contract: local stage overrides the DynamoDB endpoint via env, prod does not."""

import importlib.util
import json
from pathlib import Path

# Load the sibling handler.py under a unique module name — functions share basenames.
_SPEC = importlib.util.spec_from_file_location(
    "health_handler", str(Path(__file__).resolve().parent / "handler.py")
)
handler = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(handler)


class _FakeBotoClient:
    def __init__(self, describe_result=None, describe_error=None):
        self.describe_result = describe_result or {"Table": {"TableName": "keicarhub-local-main", "ItemCount": 0}}
        self.describe_error = describe_error
        self.describe_calls = []

    def describe_table(self, TableName):
        self.describe_calls.append(TableName)
        if self.describe_error:
            raise self.describe_error
        return self.describe_result


def _install(monkeypatch, fake):
    """Point handler.create_client at boto3.client replaced by our recorder."""
    client_calls = []

    def fake_boto_client(service_name, **kwargs):
        client_calls.append((service_name, kwargs))
        return fake

    monkeypatch.setattr(handler.boto3, "client", fake_boto_client)
    return client_calls


def test_returns_200_ok_with_table_name_and_item_count(monkeypatch):
    fake = _FakeBotoClient(describe_result={"Table": {"TableName": "keicarhub-local-main", "ItemCount": 3}})
    _install(monkeypatch, fake)
    monkeypatch.delenv("DYNAMO_ENDPOINT", raising=False)
    monkeypatch.setenv("TABLE_NAME", "keicarhub-local-main")

    res = handler.handler({}, None)
    assert res["statusCode"] == 200
    assert res["headers"]["content-type"] == "application/json"
    assert json.loads(res["body"]) == {"status": "ok", "table": "keicarhub-local-main", "itemCount": 3}


def test_points_client_at_dynamo_endpoint_when_set_local_stage(monkeypatch):
    fake = _FakeBotoClient()
    calls = _install(monkeypatch, fake)
    monkeypatch.setenv("DYNAMO_ENDPOINT", "http://host.docker.internal:8000")
    monkeypatch.setenv("TABLE_NAME", "keicarhub-local-main")

    handler.handler({}, None)
    assert calls[0][0] == "dynamodb"
    assert calls[0][1]["endpoint_url"] == "http://host.docker.internal:8000"
    assert calls[0][1]["region_name"] == "ap-northeast-1"


def test_always_pins_an_explicit_region(monkeypatch):
    fake = _FakeBotoClient()
    calls = _install(monkeypatch, fake)
    monkeypatch.delenv("DYNAMO_ENDPOINT", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)
    monkeypatch.setenv("TABLE_NAME", "keicarhub-local-main")

    handler.handler({}, None)
    assert calls[0][1] == {"region_name": "ap-northeast-1"}


def test_describes_the_table_named_by_table_name(monkeypatch):
    fake = _FakeBotoClient()
    _install(monkeypatch, fake)
    monkeypatch.setenv("TABLE_NAME", "keicarhub-local-main")

    handler.handler({}, None)
    assert fake.describe_calls == ["keicarhub-local-main"]


def test_returns_500_with_error_message_when_dynamo_unreachable(monkeypatch):
    fake = _FakeBotoClient(describe_error=RuntimeError("connection refused"))
    _install(monkeypatch, fake)
    monkeypatch.setenv("TABLE_NAME", "keicarhub-local-main")

    res = handler.handler({}, None)
    assert res["statusCode"] == 500
    assert json.loads(res["body"])["error"] == "connection refused"
