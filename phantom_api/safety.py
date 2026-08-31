from typing import Any


REQUIRED_SYNTHETIC_FIELDS = {"id", "safe", "execution_mode", "description"}


def validate_synthetic_catalog(scenarios: list[dict[str, Any]]) -> None:
    """Reject scenario catalogs that cross PHANTOM's synthetic-only boundary."""
    for scenario in scenarios:
        missing = REQUIRED_SYNTHETIC_FIELDS - scenario.keys()
        if missing:
            raise ValueError(f"Synthetic-only scenario is missing fields: {sorted(missing)}")
        if scenario["safe"] is not True:
            raise ValueError("PHANTOM accepts synthetic-only safe scenarios.")
        if scenario["execution_mode"] != "synthetic_telemetry":
            raise ValueError("PHANTOM accepts synthetic-only telemetry scenarios.")
        if not isinstance(scenario["description"], str) or not scenario["description"].strip():
            raise ValueError("Synthetic-only scenarios require a safety description.")
