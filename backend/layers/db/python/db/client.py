"""Shared DynamoDB resource factory for the db layer.

Same endpoint-override contract as the health function (todo.md Step 8): an EMPTY
endpoint means "no override" — prod goes to real AWS; local sam/test flows pass the
DynamoDB Local endpoint explicitly.

The AWS Lambda Python runtime bundles boto3, so this layer needs no vendored deps.

DynamoDB Local with -sharedDb namespaces data by (region + credentials). These are
the ONLY local values — they MUST match scripts/create-local-table.ps1 and
scripts/start-local-api.ps1 (see the note in those files) or functions/tests will
see an "empty" database.
"""

import os

import boto3

LOCAL_DYNAMO = {
    "endpoint_url": "http://localhost:8000",
    "region_name": "ap-northeast-1",
    "aws_access_key_id": "local",
    "aws_secret_access_key": "local",
}


def create_resource(
    endpoint_url=None,
    region_name=None,
    aws_access_key_id=None,
    aws_secret_access_key=None,
):
    """boto3 dynamodb RESOURCE — the DocClient equivalent (plain-dict items in/out)."""
    options = {"region_name": region_name or os.environ.get("AWS_REGION") or "ap-northeast-1"}
    if endpoint_url:
        options["endpoint_url"] = endpoint_url
    if aws_access_key_id:
        options["aws_access_key_id"] = aws_access_key_id
    if aws_secret_access_key:
        options["aws_secret_access_key"] = aws_secret_access_key
    return boto3.resource("dynamodb", **options)


def create_local_resource():
    return create_resource(**LOCAL_DYNAMO)
