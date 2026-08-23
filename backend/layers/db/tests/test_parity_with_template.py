"""Prod-parity guard (AGENTS.md rule 4): infra/template.yaml's MainTable must be
equivalent to the canonical schema module used by DynamoDB Local and the pytest
table. Drift fails the suite.
"""

from pathlib import Path

import yaml

from db.schema import table_definition

TEMPLATE_PATH = Path(__file__).resolve().parents[4] / "infra" / "template.yaml"


# CloudFormation intrinsic tags used anywhere in the template -> plain values.
# If a NEW tag appears, PyYAML raises ConstructorError — extend these lists.
class _CFLoader(yaml.SafeLoader):
    pass


def _scalar(loader, node):
    return loader.construct_scalar(node)


def _sequence(loader, node):
    return loader.construct_sequence(node)


for _tag in ("!Sub", "!Ref", "!GetAtt", "!GetAZs"):
    _CFLoader.add_constructor(_tag, _scalar)
for _tag in ("!Equals", "!Join", "!If", "!FindInMap"):
    _CFLoader.add_constructor(_tag, _sequence)


with TEMPLATE_PATH.open(encoding="utf-8") as fh:
    _template = yaml.load(fh, Loader=_CFLoader)

LIVE = _template["Resources"]["MainTable"]["Properties"]
WANT = table_definition("irrelevant-name")


def _by_name(definitions):
    return {d["AttributeName"]: d for d in definitions}


def _gsi_map(gsis):
    return {g["IndexName"]: {"KeySchema": g["KeySchema"], "Projection": g["Projection"]} for g in gsis}


def test_attribute_definitions_match():
    assert _by_name(LIVE["AttributeDefinitions"]) == _by_name(WANT["AttributeDefinitions"])


def test_table_key_schema_matches():
    assert LIVE["KeySchema"] == WANT["KeySchema"]


def test_gsi_names_key_schemas_and_projections_match():
    assert _gsi_map(LIVE["GlobalSecondaryIndexes"]) == _gsi_map(WANT["GlobalSecondaryIndexes"])


def test_billing_mode_is_pay_per_request_in_both():
    assert LIVE["BillingMode"] == "PAY_PER_REQUEST"
    assert WANT["BillingMode"] == "PAY_PER_REQUEST"
