"""THE public-response serializer (docs/data-model.md principle 3).

Generic by design: ANY attribute starting with internal_ is stripped, and so are
storage keys (pk/sk/gsi*). Adding a new internal field needs no change here —
todo.md Step 31's "no auction leakage" contract test rides on exactly this module.
"""

from .errors import InternalLeakError

INTERNAL_PREFIX = "internal_"
STORAGE_KEYS = frozenset(
    {"pk", "sk", "gsi1pk", "gsi1sk", "gsi2pk", "gsi2sk", "gsi3pk", "gsi3sk"}
)


def strip_internal(item):
    """Remove internal_* attributes only (keeps pk/sk/gsi — used internally by admin paths)."""
    if not isinstance(item, dict):
        return item
    return {k: v for k, v in item.items() if not k.startswith(INTERNAL_PREFIX)}


def to_public(item):
    """Full public shape: internal_* AND storage keys removed. Use for anything a
    customer-facing API returns."""
    if not isinstance(item, dict):
        return item
    return {
        k: v
        for k, v in item.items()
        if not k.startswith(INTERNAL_PREFIX) and k not in STORAGE_KEYS
    }


def assert_no_internal_leak(obj, label="response"):
    """Guard for public endpoints that should NEVER see internal data: raises loudly
    (InternalLeakError) if an internal key slipped through, instead of silently shipping it."""

    def check(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if key.startswith(INTERNAL_PREFIX):
                    raise InternalLeakError(
                        f"internal field leaked into {label} at {path}{key}"
                    )
                check(value, f"{path}{key}.")
        elif isinstance(node, list):
            for value in node:
                check(value, path)

    check(obj, "")
