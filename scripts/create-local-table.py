#!/usr/bin/env python
# Creates the keicarhub single table in DynamoDB Local from the CANONICAL schema module
# (backend/layers/db/python/db/schema.py) - the same definition the SAM template mirrors
# and pytest parity-tests (todo.md Steps 14/15/20). Also ensures the media bucket exists
# in LocalStack S3 (keicarhub-local-media - matches infra/template.yaml, todo.md Step 29).
#
# Idempotent: skips creation when the table exists with the current schema.
# If the existing table's schema has drifted, it is DELETED and recreated - local dev
# data is in-memory and disposable.
#
# DynamoDB Local -sharedDb namespaces data by (region + credentials); the identity below
# MUST match scripts/start-local-api.ps1 or sam local functions see an "empty" DB.

import sys
import time
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "layers" / "db" / "python"))

from db.schema import table_definition  # noqa: E402

TABLE_NAME = "keicarhub-local-main"
MEDIA_BUCKET = "keicarhub-local-media"
CLIENT = boto3.client(
    "dynamodb",
    endpoint_url="http://localhost:8000",
    region_name="ap-northeast-1",
    aws_access_key_id="local",
    aws_secret_access_key="local",
)
S3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:4566",
    region_name="ap-northeast-1",
    aws_access_key_id="local",
    aws_secret_access_key="local",
)


def _norm_attrs(attrs):
    return sorted(attrs, key=lambda a: a["AttributeName"])


def _norm_keys(keys):
    return "|".join(f"{k['AttributeName']}:{k['KeyType']}" for k in keys)


def _norm_gsis(gsis):
    return [
        f"{g['IndexName']}[{_norm_keys(g['KeySchema'])}]+{g['Projection']['ProjectionType']}"
        for g in sorted(gsis or [], key=lambda g: g["IndexName"])
    ]


def _schema_matches(live):
    want = table_definition(TABLE_NAME)
    return (
        _norm_attrs(live["AttributeDefinitions"]) == _norm_attrs(want["AttributeDefinitions"])
        and _norm_keys(live["KeySchema"]) == _norm_keys(want["KeySchema"])
        and _norm_gsis(live.get("GlobalSecondaryIndexes"))
        == _norm_gsis(want["GlobalSecondaryIndexes"])
    )


def _describe():
    try:
        return CLIENT.describe_table(TableName=TABLE_NAME)["Table"]
    except ClientError as err:
        if err.response["Error"]["Code"] == "ResourceNotFoundException":
            return None
        raise SystemExit(
            f'DynamoDB Local not reachable on http://localhost:8000 - run "docker compose up -d" '
            f"first. ({err})"
        )


def _wait_for_active():
    for _ in range(50):
        table = _describe()  # exits if the emulator dies mid-create
        gsis = table.get("GlobalSecondaryIndexes") or []
        if table["TableStatus"] == "ACTIVE" and all(g["IndexStatus"] == "ACTIVE" for g in gsis):
            return table
        time.sleep(0.2)
    raise SystemExit(f"Timed out waiting for {TABLE_NAME} to become ACTIVE")


def _ensure_media_bucket():
    try:
        S3.head_bucket(Bucket=MEDIA_BUCKET)
        print(f"Media bucket {MEDIA_BUCKET} already exists - nothing to do.")
        return
    except ClientError:
        pass  # 404 -> create below
    except BotoCoreError as err:
        raise SystemExit(
            f'LocalStack not reachable on http://localhost:4566 - run "docker compose up -d" '
            f"first. ({err})"
        )
    try:
        # LocalStack rejects an unspecified location constraint for region-specific endpoints.
        S3.create_bucket(
            Bucket=MEDIA_BUCKET,
            CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"},
        )
        print(f"Media bucket {MEDIA_BUCKET} ready (LocalStack S3 on http://localhost:4566).")
    except (BotoCoreError, ClientError) as err:
        raise SystemExit(f"Failed to create {MEDIA_BUCKET} in LocalStack: {err}")


def main():
    existing = _describe()
    if existing:
        if _schema_matches(existing):
            gsis = ", ".join(g["IndexName"] for g in existing.get("GlobalSecondaryIndexes") or [])
            print(f"Table {TABLE_NAME} already exists with the current schema - nothing to do.")
            print(f"GSIs: {gsis}")
            _ensure_media_bucket()
            return
        print(f"Table {TABLE_NAME} exists but its schema drifted - recreating.")
        print("(Local dev data is in-memory and disposable.)")
        CLIENT.delete_table(TableName=TABLE_NAME)
        time.sleep(0.5)

    CLIENT.create_table(**table_definition(TABLE_NAME))
    table = _wait_for_active()
    gsis = ", ".join(g["IndexName"] for g in table.get("GlobalSecondaryIndexes") or [])
    print(f"Table {TABLE_NAME} ready. GSIs: {gsis}")
    _ensure_media_bucket()


if __name__ == "__main__":
    main()
