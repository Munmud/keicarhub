"""Section C template guard (todo.md Steps 21/24/25): asserts the Cognito resources
and the HTTP API authorizer wiring in infra/template.yaml so the template cannot
silently drift from the auth design. TDD red-first: written BEFORE the template
changes (same CFN-loader pattern as layers/db/tests/test_parity_with_template.py).
"""

from pathlib import Path

import yaml

TEMPLATE_PATH = Path(__file__).resolve().parents[4] / "infra" / "template.yaml"


# CloudFormation intrinsic tags -> plain values (scalars collapse to their text,
# so !Ref LogicalId becomes the string "LogicalId" — asserted literally below).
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


def resources():
    with TEMPLATE_PATH.open(encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_CFLoader)["Resources"]


# --- Step 21: Cognito User Pool client + staff group ---------------------------

def test_user_pool_client_is_a_public_spa_client():
    client = resources()["UserPoolClient"]["Properties"]
    assert client["GenerateSecret"] is False
    assert "ALLOW_USER_PASSWORD_AUTH" in client["ExplicitAuthFlows"]
    assert "ALLOW_REFRESH_TOKEN_AUTH" in client["ExplicitAuthFlows"]
    assert client["PreventUserExistenceErrors"] is True


def test_staff_group_is_named_staff_in_the_pool():
    group = resources()["StaffGroup"]["Properties"]
    assert group["GroupName"] == "staff"
    assert group["UserPoolId"] == "UserPool"  # !Ref -> logical id via the loader


def test_mock_issuer_stays_local_only():
    assert resources()["LocalIssuerFunction"].get("Condition") == "IsLocal"


# --- Steps 24/25: HTTP API Lambda authorizer wiring -----------------------------

def test_http_api_declares_the_payload_v2_lambda_authorizer():
    auth = resources()["HttpApi"]["Properties"]["Auth"]["Authorizers"]["JwtAuth"]
    assert auth["FunctionArn"] == "AuthorizerFunction.Arn"  # !GetAtt -> literal
    assert auth["AuthorizerPayloadFormatVersion"] == "2.0"
    assert auth["EnableSimpleResponses"] is True
    # IdentitySource is OAuth2-only per SAM validation — a Lambda authorizer gets
    # the whole request (headers included) by default.
    assert "IdentitySource" not in auth


def test_auth_me_route_is_protected_by_jwt_auth():
    me_event = resources()["MeFunction"]["Properties"]["Events"]["Me"]
    assert me_event["Properties"]["Path"] == "/auth/me"
    assert me_event["Properties"]["Method"] == "GET"
    # Per-route auth lives under the event's Properties (SAM docs: HttpApiFunctionAuth)
    assert me_event["Properties"]["Auth"]["Authorizer"] == "JwtAuth"


def test_public_routes_stay_open():
    for fn, ev in (("HelloFunction", "Hello"), ("HealthFunction", "Health")):
        assert "Auth" not in resources()[fn]["Properties"]["Events"][ev]


def test_section_c_functions_attach_the_expected_layers():
    expected = {
        "SignupFunction": ["DbDataLayer"],
        "LoginFunction": ["DbDataLayer", "AuthDataLayer"],
        "MeFunction": ["DbDataLayer", "AuthDataLayer"],
        "AuthorizerFunction": ["AuthDataLayer"],
    }
    for fn, want in expected.items():
        assert resources()[fn]["Properties"]["Layers"] == want, fn


def test_auth_functions_carry_the_auth_mode_env_var():
    for fn in ("SignupFunction", "LoginFunction", "MeFunction", "AuthorizerFunction"):
        env = resources()[fn]["Properties"]["Environment"]["Variables"]
        assert env["AUTH_MODE"] == "AuthMode", fn  # plain !Ref of a parameter


def test_outputs_expose_pool_and_client_ids():
    outputs = template_outputs()
    assert outputs["UserPoolId"]["Value"] == "UserPool"  # !Ref
    assert outputs["UserPoolClientId"]["Value"] == "UserPoolClient"


def template_outputs():
    with TEMPLATE_PATH.open(encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_CFLoader)["Outputs"]
