"""Section E template guard (todo.md Step 36): every /admin* HttpApi route must sit
behind JwtAuth (the authorizer additionally requires the staff group for /admin/*),
and the admin function needs s3:PutObject on the media bucket for presigned uploads.
TDD red-first — written BEFORE the template changes (same CFN-loader pattern as
layers/auth/tests/test_template_auth.py)."""

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]


class _CfnLoader(yaml.SafeLoader):
    """Tolerates CloudFormation intrinsics (!Ref/!Sub/!Equals/...) — they become
    plain strings/lists/dicts."""


def _unknown_tag(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return [loader.construct_object(child) for child in node.value]
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    return None


_CfnLoader.add_multi_constructor("!", _unknown_tag)


def _template():
    return yaml.load((REPO / "infra" / "template.yaml").read_text(encoding="utf-8"), Loader=_CfnLoader)


def test_every_admin_route_requires_jwt_auth():
    admin_routes = []
    for fn_name, resource in _template()["Resources"].items():
        if resource.get("Type") != "AWS::Serverless::Function":
            continue
        for event_name, event in ((resource.get("Properties") or {}).get("Events") or {}).items():
            if event.get("Type") != "HttpApi":
                continue
            props = event["Properties"]
            path = props["Path"]
            if path == "/admin" or path.startswith("/admin/"):
                admin_routes.append(f"{fn_name}/{event_name} {props['Method'].upper()} {path}")
                assert (props.get("Auth") or {}).get("Authorizer") == "JwtAuth", (
                    f"{fn_name}/{event_name} ({props['Method'].upper()} {path}) is an admin route without JwtAuth"
                )
    assert admin_routes, "expected at least one /admin route in the template"


def test_admin_listings_function_can_put_into_the_media_bucket():
    fn = _template()["Resources"]["AdminListingsFunction"]["Properties"]
    text = yaml.safe_dump(fn.get("Policies"))
    assert "s3:PutObject" in text, "AdminListingsFunction must be allowed s3:PutObject for presigned uploads"
    assert "${MediaBucket.Arn}" in text, "the PutObject policy must target the MediaBucket"
