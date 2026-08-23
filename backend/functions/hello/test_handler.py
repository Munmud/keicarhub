"""TDD red-first: this test is written BEFORE handler.py exists (todo.md Step 9)."""

import importlib.util
import json
from pathlib import Path

# Load the sibling handler.py under a unique module name — functions share basenames.
_SPEC = importlib.util.spec_from_file_location(
    "hello_handler", str(Path(__file__).resolve().parent / "handler.py")
)
handler_module = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(handler_module)
handler = handler_module.handler


def test_returns_200_with_json_body_containing_a_keicarhub_message():
    res = handler({"requestContext": {"requestId": "req-123"}}, None)
    assert res["statusCode"] == 200
    assert res["headers"]["content-type"] == "application/json"
    body = json.loads(res["body"])
    assert "keicarhub" in body["message"].lower()


def test_echoes_the_api_request_id_for_request_tracing():
    res = handler({"requestContext": {"requestId": "req-123"}}, None)
    body = json.loads(res["body"])
    assert body["requestId"] == "req-123"


def test_does_not_crash_when_request_context_is_missing_direct_invoke():
    res = handler({}, None)
    assert res["statusCode"] == 200
