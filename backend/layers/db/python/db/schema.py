"""Single source of truth for the MainTable PHYSICAL schema (docs/data-model.md).

Consumed by:
  - scripts/create-local-table.py  (DynamoDB Local table, todo.md Step 15)
  - backend/layers/db/tests/conftest.py (dedicated keicarhub-test-main table, Step 20)
infra/template.yaml's MainTable mirrors this definition — any drift fails the suite
via backend/layers/db/tests/test_parity_with_template.py.
"""

GSI_ATTRIBUTES = [
    {"AttributeName": "gsi1pk", "AttributeType": "S"},
    {"AttributeName": "gsi1sk", "AttributeType": "S"},
    {"AttributeName": "gsi2pk", "AttributeType": "S"},
    {"AttributeName": "gsi2sk", "AttributeType": "S"},
    {"AttributeName": "gsi3pk", "AttributeType": "S"},
    {"AttributeName": "gsi3sk", "AttributeType": "S"},
]


def _gsi(index_name, pk_name, sk_name):
    return {
        "IndexName": index_name,
        "KeySchema": [
            {"AttributeName": pk_name, "KeyType": "HASH"},
            {"AttributeName": sk_name, "KeyType": "RANGE"},
        ],
        "Projection": {"ProjectionType": "ALL"},  # item counts stay tiny; ALL keeps every query projection-free
    }


KEY_SCHEMA = [
    {"AttributeName": "pk", "KeyType": "HASH"},
    {"AttributeName": "sk", "KeyType": "RANGE"},
]


def table_definition(table_name):
    """The Create-able definition of the single MainTable, for a given table name."""
    return {
        "TableName": table_name,
        "BillingMode": "PAY_PER_REQUEST",
        "AttributeDefinitions": [
            {"AttributeName": "pk", "AttributeType": "S"},
            {"AttributeName": "sk", "AttributeType": "S"},
            *GSI_ATTRIBUTES,
        ],
        "KeySchema": KEY_SCHEMA,
        "GlobalSecondaryIndexes": [
            _gsi("gsi1", "gsi1pk", "gsi1sk"),
            _gsi("gsi2", "gsi2pk", "gsi2sk"),
            _gsi("gsi3", "gsi3pk", "gsi3sk"),
        ],
    }


# Dedicated test table — NEVER the dev table (tests write freely; conftest recreates it each run).
TEST_TABLE_NAME = "keicarhub-test-main"
