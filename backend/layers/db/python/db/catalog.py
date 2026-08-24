"""Canonical vehicle catalog (docs/study/vehicle-catalog.md — client-approved 2026-08-24).

`model` is not free text: every listing's model must be one of the canonical
values below, and `vehicle_class` is DERIVED from the model here — never
supplied by staff — so model and class can never disagree.
"""

from .errors import ValidationError

# Declared enum (docs/study/vehicle-catalog.md §3). COMPACT is currently unused
# but kept so future catalog additions need no enum migration.
VEHICLE_CLASSES = ["KEI", "COMPACT", "SUV", "MPV"]

# The client's 28 handwritten entries -> 27 stored values: Atrai Van and Atrai
# Wagon stay distinct (different bodies); Hijet Van/Truck share ONE canonical
# value (single canonical article per the catalog's cross-reference).
_MODELS = {
    "Daihatsu Atrai": "KEI",
    "Daihatsu Atrai Wagon": "KEI",
    "Daihatsu Cast": "KEI",
    "Daihatsu Coo": "MPV",
    "Daihatsu Copen": "KEI",
    "Daihatsu Esse": "KEI",
    "Daihatsu Hijet": "KEI",
    "Daihatsu Mebius": "MPV",
    "Daihatsu Mira": "KEI",
    "Daihatsu Mira Cocoa": "KEI",
    "Daihatsu Mira Gino": "KEI",
    "Daihatsu Mira Tocot": "KEI",
    "Daihatsu Mira e:S": "KEI",
    "Daihatsu Move": "KEI",
    "Daihatsu Move Canbus": "KEI",
    "Daihatsu Move Conte": "KEI",
    "Daihatsu Move Latte": "KEI",
    "Daihatsu Sonica": "KEI",
    "Daihatsu Taft": "KEI",
    "Daihatsu Tanto": "KEI",
    "Daihatsu Tanto Exe": "KEI",
    "Daihatsu Wake": "KEI",
    "Daihatsu Naked": "KEI",
    "Daihatsu Terios": "SUV",
    "Daihatsu Terios Kid": "KEI",
    "Daihatsu Rocky": "SUV",
    "Daihatsu Thor": "MPV",
}

MODELS = sorted(_MODELS)


def is_known_model(model):
    return model in _MODELS


def vehicle_class_of(model):
    try:
        return _MODELS[model]
    except KeyError:
        raise ValidationError(
            f"model '{model}' is not in the canonical catalog (docs/study/vehicle-catalog.md)"
        ) from None
