import ast
import copy
import sys
from pathlib import Path

import pytest

import phantom_api
from phantom_api.catalog import SAFE_SCENARIOS
from phantom_api.safety import validate_scenario_events, validate_synthetic_catalog

ALLOWED_STANDARD_MODULES = {
    "collections",
    "contextlib",
    "datetime",
    "hashlib",
    "json",
    "os",
    "pathlib",
    "sqlite3",
    "threading",
    "typing",
    "uuid",
}


def test_catalog_validation_rejects_non_synthetic_or_live_activity_scenarios():
    unsafe_catalog = [
        {
            "id": "unsafe-fixture",
            "safe": False,
            "execution_mode": "live_execution",
            "description": "This fixture must never be accepted.",
        }
    ]

    with pytest.raises(ValueError, match="synthetic-only"):
        validate_synthetic_catalog(unsafe_catalog)


def test_catalog_validation_accepts_safe_synthetic_scenarios():
    validate_synthetic_catalog(
        [
            {
                "id": "safe-fixture",
                "safe": True,
                "execution_mode": "synthetic_telemetry",
                "description": "Synthetic telemetry only.",
            }
        ]
    )


def test_catalog_validation_rejects_scenarios_without_benign_events():
    catalog = copy.deepcopy(SAFE_SCENARIOS)
    catalog[0]["events"] = [event for event in catalog[0]["events"] if event["expected"] == "detect"]

    with pytest.raises(ValueError, match="benign"):
        validate_scenario_events(catalog)


def test_catalog_validation_rejects_events_with_unknown_fields():
    catalog = copy.deepcopy(SAFE_SCENARIOS)
    catalog[0]["events"][0]["fields"]["process.nmae"] = "typo"

    with pytest.raises(ValueError, match="unknown fields"):
        validate_scenario_events(catalog)


def test_application_code_imports_no_process_or_network_modules():
    imported = set()
    for path in Path(phantom_api.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module.split(".")[0])

    assert imported & sys.stdlib_module_names <= ALLOWED_STANDARD_MODULES
    assert imported - sys.stdlib_module_names <= {"fastapi", "phantom_api", "pydantic"}
