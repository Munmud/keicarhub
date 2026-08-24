"""Session plumbing for FUNCTION tests (todo.md Steps 22-25).

Mirrors layers/db/tests/conftest.py but creates a SEPARATE disposable table
(keicarhub-test-func-main) that handler tests point TABLE_NAME at — never the dev
table (keicarhub-local-main) nor the db suite's keicarhub-test-main. Requires
`docker compose up -d` (DynamoDB Local), same as the db-layer suite.
"""

import sys
import time
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import ClientError

# Belt-and-braces alongside backend/pytest.ini (handlers import the db layer).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "layers" / "db" / "python"))

from db.client import LOCAL_DYNAMO  # noqa: E402
from db.schema import table_definition  # noqa: E402

FUNC_TABLE_NAME = "keicarhub-test-func-main"

ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"
SECRET = "unit-test-secret-0123456789-0123456789"


@pytest.fixture(scope="session")
def func_table():
    resource = boto3.resource("dynamodb", **LOCAL_DYNAMO)
    client = resource.meta.client

    try:
        client.describe_table(TableName=FUNC_TABLE_NAME)
        client.delete_table(TableName=FUNC_TABLE_NAME)
        time.sleep(0.3)  # let DynamoDB Local finish the delete before recreating
    except ClientError as err:
        if err.response["Error"]["Code"] != "ResourceNotFoundException":
            pytest.fail(
                f'DynamoDB Local not reachable at {LOCAL_DYNAMO["endpoint_url"]} — '
                f'run "docker compose up -d" first. ({err})'
            )

    try:
        client.create_table(**table_definition(FUNC_TABLE_NAME))
    except ClientError as err:
        pytest.fail(f"Failed to create {FUNC_TABLE_NAME}: {err}")

    for _ in range(50):
        table = client.describe_table(TableName=FUNC_TABLE_NAME)["Table"]
        gsis = table.get("GlobalSecondaryIndexes") or []
        if table["TableStatus"] == "ACTIVE" and all(g["IndexStatus"] == "ACTIVE" for g in gsis):
            break
        time.sleep(0.2)
    else:
        pytest.fail(f"Timed out waiting for {FUNC_TABLE_NAME} to become ACTIVE")

    yield resource.Table(FUNC_TABLE_NAME)

    try:
        client.delete_table(TableName=FUNC_TABLE_NAME)
    except ClientError:
        pass  # stale table is harmless — recreated next run


@pytest.fixture()
def db_env(monkeypatch):
    """Point handler code at the disposable table + local-mode auth env.

    AWS identity/region are pinned to match the scripts (DynamoDB Local with
    -sharedDb namespaces by region + credentials — see db/client.py).
    """
    monkeypatch.setenv("TABLE_NAME", FUNC_TABLE_NAME)
    monkeypatch.setenv("DYNAMO_ENDPOINT", LOCAL_DYNAMO["endpoint_url"])
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", LOCAL_DYNAMO["aws_access_key_id"])
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", LOCAL_DYNAMO["aws_secret_access_key"])
    monkeypatch.setenv("AWS_REGION", LOCAL_DYNAMO["region_name"])
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("TOKEN_ISSUER", ISSUER)
    monkeypatch.setenv("TOKEN_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("LOCAL_JWT_SECRET", SECRET)
