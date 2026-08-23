"""Step 12 smoke-test handler — proves the HTTP API → Lambda path (unit-tested in test_handler.py)."""


def handler(event, context):
    request_context = (event or {}).get("requestContext") or {}
    request_id = request_context.get("requestId", "direct-invoke")
    return {
        "statusCode": 200,
        "headers": {"content-type": "application/json"},
        "body": '{"message": "hello from keicarhub lambda", "requestId": "%s"}' % request_id,
    }
