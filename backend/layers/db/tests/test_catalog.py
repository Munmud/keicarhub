"""Canonical vehicle catalog (docs/study/vehicle-catalog.md, client-approved 2026-08-24).

`model` is NOT free text: values must come from the 28-entry client catalog, and
`vehicle_class` is derived from the model (never entered by staff).
"""

import pytest

from db import catalog
from db.errors import ValidationError


def test_catalog_covers_all_28_client_entries_as_27_canonical_values():
    # 28 client entries -> 27 stored values: Atrai Van/Wagon stay distinct;
    # Hijet Van/Truck share ONE value (single canonical article per the catalog).
    assert len(catalog.MODELS) == 27
    expected = {
        "Daihatsu Atrai", "Daihatsu Atrai Wagon", "Daihatsu Cast", "Daihatsu Coo",
        "Daihatsu Copen", "Daihatsu Esse", "Daihatsu Hijet", "Daihatsu Mebius",
        "Daihatsu Mira", "Daihatsu Mira Cocoa", "Daihatsu Mira Gino",
        "Daihatsu Mira Tocot", "Daihatsu Mira e:S", "Daihatsu Move",
        "Daihatsu Move Canbus", "Daihatsu Move Conte", "Daihatsu Move Latte",
        "Daihatsu Sonica", "Daihatsu Taft", "Daihatsu Tanto", "Daihatsu Tanto Exe",
        "Daihatsu Wake", "Daihatsu Naked", "Daihatsu Terios", "Daihatsu Terios Kid",
        "Daihatsu Rocky", "Daihatsu Thor",
    }
    assert set(catalog.MODELS) == expected
    assert all(catalog.is_known_model(m) for m in expected)


def test_vehicle_class_mapping_matches_catalog_section_3():
    assert catalog.vehicle_class_of("Daihatsu Coo") == "MPV"
    assert catalog.vehicle_class_of("Daihatsu Mebius") == "MPV"
    assert catalog.vehicle_class_of("Daihatsu Thor") == "MPV"
    assert catalog.vehicle_class_of("Daihatsu Terios") == "SUV"
    assert catalog.vehicle_class_of("Daihatsu Rocky") == "SUV"
    # every other model is KEI — incl. the kei-classed sibling of Terios
    assert catalog.vehicle_class_of("Daihatsu Tanto Exe") == "KEI"
    assert catalog.vehicle_class_of("Daihatsu Mira e:S") == "KEI"
    assert catalog.vehicle_class_of("Daihatsu Terios Kid") == "KEI"


def test_every_model_maps_to_a_declared_class():
    assert set(catalog.VEHICLE_CLASSES) == {"KEI", "COMPACT", "SUV", "MPV"}  # COMPACT reserved
    for model in catalog.MODELS:
        assert catalog.vehicle_class_of(model) in catalog.VEHICLE_CLASSES


def test_unknown_model_raises_instead_of_defaulting_to_kei():
    with pytest.raises(ValidationError, match="catalog"):
        catalog.vehicle_class_of("Daihatsu Suplex")
    assert not catalog.is_known_model("Daihatsu Suplex")


def test_spelling_corrections_are_locked_in():
    assert catalog.is_known_model("Daihatsu Tanto Exe")  # old notes' "Exse" was wrong
    assert not catalog.is_known_model("Daihatsu Tanto Exse")
    assert catalog.is_known_model("Daihatsu Mira e:S")  # capital S per Wikipedia
    assert not catalog.is_known_model("Daihatsu Mira e:s")
