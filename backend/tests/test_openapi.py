"""Contract tests keeping docs/openapi.yaml honest (docs/decisions/api-contracts-pydantic-openapi.md).

- freshness: regenerating the spec in-memory must reproduce the committed file
  byte-for-byte — after any models/route change, run scripts/generate_openapi.py
- parity: every HttpApi event in infra/template.yaml appears in the spec and vice
  versa (no undocumented routes, no phantom routes)
- $refs: every #/components/schemas/* reference resolves
- models: query alias (?type= -> listing_type) + Decimal-as-number at the edge
"""

import importlib.util
import re
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _CfnLoader(yaml.SafeLoader):
    """Tolerates CloudFormation intrinsics (!Ref/!Sub/!Equals/...) — they become
    plain strings/lists/dicts; route paths+methods never use them."""


def _unknown_tag(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return [loader.construct_object(child) for child in node.value]
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    return None


_CfnLoader.add_multi_constructor("!", _unknown_tag)


@pytest.fixture(scope="module")
def generator():
    return _load("keicarhub_generate_openapi", REPO / "scripts" / "generate_openapi.py")


@pytest.fixture(scope="module")
def spec(generator):
    return yaml.safe_load(generator.build_spec_text())


def test_committed_spec_is_fresh(generator):
    committed = (REPO / "docs" / "openapi.yaml").read_text(encoding="utf-8")
    assert generator.build_spec_text() == committed, (
        "docs/openapi.yaml is stale — run: backend\\.venv\\Scripts\\python.exe scripts\\generate_openapi.py"
    )


def test_every_template_route_is_documented_and_vice_versa(spec):
    template = yaml.load((REPO / "infra" / "template.yaml").read_text(encoding="utf-8"), Loader=_CfnLoader)
    template_routes = set()
    for resource in template["Resources"].values():
        if resource.get("Type") != "AWS::Serverless::Function":
            continue
        for event in ((resource.get("Properties") or {}).get("Events") or {}).values():
            if event.get("Type") == "HttpApi":
                props = event["Properties"]
                template_routes.add((props["Path"], props["Method"].upper()))
    spec_routes = {
        (path, method.upper())
        for path, ops in spec["paths"].items()
        for method in ops
        if method.lower() in {"get", "post", "put", "patch", "delete"}
    }
    assert template_routes == spec_routes, (
        f"spec/template route drift — only in template: {template_routes - spec_routes}, "
        f"only in spec: {spec_routes - template_routes}"
    )


def test_every_schema_ref_resolves(spec):
    text = yaml.safe_dump(spec)
    refs = set(re.findall(r"#/components/schemas/([A-Za-z0-9_]+)", text))
    schemas = spec["components"]["schemas"]
    assert refs, "expected at least one component $ref"
    for ref in refs:
        assert ref in schemas, f"dangling $ref: {ref}"


# --- model contracts (the things the handlers + spec both rely on) --------------


@pytest.fixture(scope="module")
def listings_models():
    return _load(
        "keicarhub_public_listings_models_testload",
        BACKEND / "functions" / "public-listings" / "models.py",
    )


def test_listings_query_accepts_the_public_type_alias(listings_models):
    query = listings_models.ListingsQuery.model_validate({"type": "IN_STOCK"})
    assert query.listing_type == "IN_STOCK"
    assert listings_models.ListingsQuery.model_validate({}).listing_type is None
    assert listings_models.ListingsQuery.model_validate({"type": ""}).listing_type is None  # absent, not 400


def test_listings_query_errors_cite_the_public_field_names(listings_models):
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as err:
        listings_models.ListingsQuery.model_validate({"type": "AUCTION"})
    assert "listing_type" in str(err.value)

    with pytest.raises(ValidationError) as err:
        listings_models.ListingsQuery.model_validate({"model": "Toyota Corolla"})
    assert "catalog" in str(err.value)

    with pytest.raises(ValidationError) as err:
        listings_models.ListingsQuery.model_validate({"limit": "many"})
    assert "limit" in str(err.value)

    with pytest.raises(ValidationError) as err:
        listings_models.ListingsQuery.model_validate({"limit": 0})
    assert "limit" in str(err.value)


def test_listing_public_dumps_decimals_as_json_numbers(listings_models):
    item = listings_models.ListingPublic.model_validate(
        {
            "listing_id": "l-1",
            "model": "Daihatsu Tanto",
            "listing_type": "IN_STOCK",
            "status": "ACTIVE",
            "estimated_total_price_yen": Decimal("124202"),
            "mileage_km": Decimal("31000"),
            "created_at": "2030-01-01T00:00:00.000Z",
            "photos": ["l-1/photo-1.jpg"],
        }
    )
    data = item.model_dump(mode="json")
    assert data["estimated_total_price_yen"] == 124202  # int, not "124202" or 124202.0
    assert data["mileage_km"] == 31000

