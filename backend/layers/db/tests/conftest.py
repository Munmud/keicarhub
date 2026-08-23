"""Shared plumbing for db-layer tests (pytest port of the Jest globalSetup/
globalTeardown + helpers.js trio from todo.md Step 20).

A session-scoped autouse fixture recreates the DEDICATED keicarhub-test-main table
in DynamoDB Local from the canonical schema module — never touches
keicarhub-local-main — and drops it afterwards (best-effort; a stale table is
harmless because it is recreated next run).

The doc client is pinned to DynamoDB Local with the SAME dummy identity the
scripts use (sharedDb namespaces by region + credentials — a mismatch makes tests
see an "empty" table).
"""

import sys
import time
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import ClientError

# Belt-and-braces alongside backend/pytest.ini's `pythonpath = layers/db/python`
# (also makes the tests runnable by IDEs that bypass pytest.ini).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from db.client import LOCAL_DYNAMO  # noqa: E402
from db.schema import TEST_TABLE_NAME, table_definition  # noqa: E402


@pytest.fixture(scope="session")
def resource():
    return boto3.resource("dynamodb", **LOCAL_DYNAMO)


@pytest.fixture(scope="session", autouse=True)
def _test_table(resource):
    client = resource.meta.client

    # Recreate from scratch every run — tests are free to write anything.
    try:
        client.describe_table(TableName=TEST_TABLE_NAME)
        client.delete_table(TableName=TEST_TABLE_NAME)
        time.sleep(0.3)  # let DynamoDB Local finish the delete before recreating
    except ClientError as err:
        if err.response["Error"]["Code"] != "ResourceNotFoundException":
            pytest.fail(
                f'DynamoDB Local not reachable at {LOCAL_DYNAMO["endpoint_url"]} — '
                f'run "docker compose up -d" first. ({err})'
            )

    try:
        client.create_table(**table_definition(TEST_TABLE_NAME))
    except ClientError as err:
        pytest.fail(f"Failed to create {TEST_TABLE_NAME}: {err}")

    for _ in range(50):
        table = client.describe_table(TableName=TEST_TABLE_NAME)["Table"]
        gsis = table.get("GlobalSecondaryIndexes") or []
        if table["TableStatus"] == "ACTIVE" and all(g["IndexStatus"] == "ACTIVE" for g in gsis):
            print(
                f"[conftest] {TEST_TABLE_NAME} ACTIVE; "
                f"GSIs: {', '.join(g['IndexName'] for g in gsis)}"
            )
            break
        time.sleep(0.2)
    else:
        pytest.fail(f"Timed out waiting for {TEST_TABLE_NAME} to become ACTIVE")

    yield

    try:
        client.delete_table(TableName=TEST_TABLE_NAME)
        print(f"[conftest] {TEST_TABLE_NAME} deleted")
    except ClientError as err:
        print(f"[conftest] could not delete {TEST_TABLE_NAME} ({err}) — continuing")


@pytest.fixture()
def table(resource):
    """A boto3 Table bound to the disposable test table."""
    return resource.Table(TEST_TABLE_NAME)
