"""Shared test fixtures and reference data used across test modules."""

import pytest


VENDOR_REGISTRY = {
    "Superior Building Services LLC": {
        "approved_categories": ["building_maintenance"],
        "default_gl_code": "6300",
    },
    "Azure Interior": {
        "approved_categories": ["building_maintenance", "capital_repair"],
        "default_gl_code": "6300",
    },
    "QualityHosting AG": {
        "approved_categories": ["software"],
        "default_gl_code": "6500",
    },
    "Amazon Web Services": {
        "approved_categories": ["software"],
        "default_gl_code": "6500",
    },
    "Sammy Maystone": {
        "approved_categories": ["building_maintenance"],
        "default_gl_code": "6300",
    },
    "GreenScape HOA Services": {
        "approved_categories": ["landscaping"],
        "default_gl_code": "6100",
    },
    "ClearWater Pool Co": {
        "approved_categories": ["pool_maintenance"],
        "default_gl_code": "6200",
    },
    "Metro Utility District": {
        "approved_categories": ["utilities"],
        "default_gl_code": "6400",
    },
    "Summit Elevator Group": {
        "approved_categories": ["capital_repair"],
        "default_gl_code": "7100",
    },
}

BUDGETS: dict[tuple[str, str], float] = {
    ("Cedar Ridge HOA", "landscaping"): 1800,
    ("Cedar Ridge HOA", "pool_maintenance"): 900,
    ("Cedar Ridge HOA", "building_maintenance"): 2200,
    ("Cedar Ridge HOA", "utilities"): 1600,
    ("Cedar Ridge HOA", "software"): 300,
    ("Cedar Ridge HOA", "capital_repair"): 0,
    ("Lakeview Villas HOA", "landscaping"): 2400,
    ("Lakeview Villas HOA", "pool_maintenance"): 1200,
    ("Lakeview Villas HOA", "building_maintenance"): 2600,
    ("Lakeview Villas HOA", "utilities"): 1900,
    ("Lakeview Villas HOA", "software"): 350,
    ("Lakeview Villas HOA", "capital_repair"): 0,
    ("Parkside Commons HOA", "landscaping"): 1500,
    ("Parkside Commons HOA", "pool_maintenance"): 0,
    ("Parkside Commons HOA", "building_maintenance"): 2000,
    ("Parkside Commons HOA", "utilities"): 1300,
    ("Parkside Commons HOA", "software"): 250,
    ("Parkside Commons HOA", "capital_repair"): 0,
}


@pytest.fixture
def vendor_registry():
    return VENDOR_REGISTRY


@pytest.fixture
def budgets():
    return BUDGETS


@pytest.fixture
def empty_log():
    return set()
