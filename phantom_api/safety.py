from typing import Any, get_args

from phantom_api.rules import EventField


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


def validate_scenario_events(scenarios: list[dict[str, Any]]) -> None:
    known_fields = set(get_args(EventField))
    for scenario in scenarios:
        events = scenario["events"]
        if {event["expected"] for event in events} != {"detect", "ignore"}:
            raise ValueError(f"{scenario['id']} needs events to detect and benign events to ignore.")
        if len({event["id"] for event in events}) != len(events):
            raise ValueError(f"{scenario['id']} has duplicate event ids.")
        for event in events:
            if unknown := event["fields"].keys() - known_fields:
                raise ValueError(f"{event['id']} uses unknown fields: {sorted(unknown)}")
            if not all(isinstance(value, str) for value in event["fields"].values()):
                raise ValueError(f"{event['id']} must hold text values only.")
