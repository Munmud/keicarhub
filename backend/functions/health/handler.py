"""Health handler — proves the Lambda → DynamoDB path (todo.md Step 12).

Step 8 contract: local stage sets DYNAMO_ENDPOINT (DynamoDB Local); prod leaves it unset so
boto3 uses the real AWS endpoint. Same code, different config.
Region is ALWAYS explicit: DynamoDB Local with -sharedDb namespaces data by (region + credentials),
and sam local containers may not inherit the shell's region — pinning it keeps namespaces aligned.
"""

import json
import os

import boto3


def create_client():
    options = {"region_name": os.environ.get("AWS_REGION") or "ap-northeast-1"}
    if os.environ.get("DYNAMO_ENDPOINT"):
        options["endpoint_url"] = os.environ["DYNAMO_ENDPOINT"]
    return boto3.client("dynamodb", **options)


def handler(event, context):
    try:
        table = create_client().describe_table(TableName=os.environ["TABLE_NAME"])["Table"]
        return {
            "statusCode": 200,
            "headers": {"content-type": "application/json"},
            "body": json.dumps(
                {"status": "ok", "table": table["TableName"], "itemCount": table["ItemCount"]}
            ),
        }
    except Exception as err:  # noqa: BLE001 — the health endpoint reports, never crashes
        return {
            "statusCode": 500,
            "headers": {"content-type": "application/json"},
            "body": json.dumps({"error": str(err)}),
        }
