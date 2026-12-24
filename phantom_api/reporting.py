from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from phantom_api.catalog import SAFE_SCENARIOS
from phantom_api.evaluator import average, detection_status, percentage
from phantom_api.timestamps import is_future, to_utc

EXERCISE_WINDOW = timedelta(hours=24)
LEGACY_SCORING = "legacy_fixed_score"

SYNTHETIC_NOTE = (
    "Synthetic results show how the evaluated rules behave on PHANTOM's built-in events. "
    "This does not show that production telemetry is collected or that a production detection works."
)
IMPORTED_NOTE = (
    "Imported results repeat what the caller observed. PHANTOM cannot verify them, "
    "and imports carry no information about false positives."
)


def label_scoring(run: dict[str, Any]) -> dict[str, Any]:
    if "scoring" in run:
        return run
    is_import = run["execution_mode"] == "imported_fixture"
    return {**run, "scoring": "imported_observation" if is_import else LEGACY_SCORING}


def build_report(runs_newest_first: Iterable[dict[str, Any]], now: datetime) -> dict[str, Any]:
    current: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    history_counts: dict[tuple[str, str, str], int] = {}
    runs_completed = detections = legacy = future = 0
    any_imported = False

    for run in map(label_scoring, runs_newest_first):
        runs_completed += 1
        any_imported = any_imported or run["execution_mode"] == "imported_fixture"
        if run["scoring"] == LEGACY_SCORING:
            legacy += 1
            continue
        detections += run["detection"]["triggered"]
        if is_future(observed_at(run), now):
            future += 1
            continue
        key = (run["execution_mode"], run["environment"], run["technique_id"])
        history_counts[key] = history_counts.get(key, 0) + 1
        if key not in current:
            current[key] = [run]
        elif same_exercise(current[key][0], run):
            current[key].append(run)

    entries = [
        (imported_entry if key[0] == "imported_fixture" else synthetic_entry)(runs, history_counts[key])
        for key, runs in current.items()
    ]
    entries.sort(key=gap_order)
    synthetic = [entry for entry in entries if entry["evidence"] == "synthetic"]
    imported = [entry for entry in entries if entry["evidence"] == "imported"]
    environments = sorted({entry["environment"] for entry in entries})
    synthetic_techniques = {entry["technique_id"] for entry in synthetic}

    return {
        "environment": describe_environments(environments),
        "environments": environments,
        "techniques_tested": len({entry["technique_id"] for entry in entries}),
        "runs_completed": runs_completed,
        "detections_triggered": detections,
        "coverage": average_score(entries) or 0,
        "highest_risk_gap": highest_risk_gap(entries),
        "legacy_fixed_score_records": legacy,
        "future_dated_records": future,
        "synthetic": {
            **section(synthetic, SYNTHETIC_NOTE),
            "untested_catalog_techniques": [
                scenario["technique_id"]
                for scenario in SAFE_SCENARIOS
                if scenario["technique_id"] not in synthetic_techniques
            ],
        },
        "imported": section(imported, IMPORTED_NOTE),
        "safety_note": (
            "Results include pre-generated fixture telemetry; no host or network activity is performed by PHANTOM."
            if any_imported
            else "All results are generated from synthetic telemetry; no host or network activity is performed."
        ),
    }


def observed_at(run: dict[str, Any]) -> datetime:
    parsed = datetime.fromisoformat(run["completed_at"])
    try:
        return to_utc(parsed)
    except ValueError:
        return to_utc(parsed.replace(tzinfo=None))


def same_exercise(newest: dict[str, Any], older: dict[str, Any]) -> bool:
    return (
        newest.get("import_id") is not None
        and newest["import_id"] == older.get("import_id")
        and observed_at(newest) - observed_at(older) <= EXERCISE_WINDOW
    )


def describe_environments(environments: list[str]) -> str:
    if not environments:
        return "No recorded environment"
    return environments[0] if len(environments) == 1 else "Multiple research environments"


def average_score(entries: list[dict[str, Any]]) -> int | None:
    return average([entry["coverage_score"] for entry in entries]) if entries else None


def gap_order(entry: dict[str, Any]) -> tuple[int, bool, str, str]:
    return (
        entry["coverage_score"],
        entry["evidence"] == "synthetic",
        entry["technique_id"],
        entry["environment"],
    )


def highest_risk_gap(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not entries or entries[0]["coverage_score"] == 100:
        return None
    fields = ("technique_id", "technique_name", "coverage_score", "environment", "evidence", "status")
    return {field: entries[0][field] for field in fields}


def section(entries: list[dict[str, Any]], note: str) -> dict[str, Any]:
    return {
        "coverage": average_score(entries),
        "techniques_tested": len({entry["technique_id"] for entry in entries}),
        "note": note,
        "techniques": entries,
    }


def entry_identity(run: dict[str, Any], records_in_history: int) -> dict[str, Any]:
    return {
        "technique_id": run["technique_id"],
        "technique_name": run["technique_name"],
        "environment": run["environment"],
        "observed_at": observed_at(run).isoformat(),
        "records_in_history": records_in_history,
    }


def synthetic_entry(runs: list[dict[str, Any]], records_in_history: int) -> dict[str, Any]:
    run = runs[0]
    evaluation = run["evaluation"]
    return {
        **entry_identity(run, records_in_history),
        "evidence": "synthetic",
        "status": run["detection"]["status"],
        "coverage_score": run["coverage_score"],
        "run_ids": [run["id"]],
        "rule_set": evaluation["rule_set"],
        "events_expected": evaluation["events_expected"],
        "events_detected": evaluation["events_detected"],
        "missed": evaluation["misses"],
        "false_positives": evaluation["false_positives"],
        "summary": evaluation["summary"],
        "improvements": evaluation["improvements"],
    }


def imported_entry(runs: list[dict[str, Any]], records_in_history: int) -> dict[str, Any]:
    missed = [run for run in runs if not run["detection"]["triggered"]]
    detected = len(runs) - len(missed)
    source = runs[0]["telemetry"]["source"]
    return {
        **entry_identity(runs[0], records_in_history),
        "evidence": "imported",
        "status": detection_status(detected, len(runs), 0),
        "coverage_score": percentage(detected, len(runs)),
        "run_ids": [run["id"] for run in runs],
        "source": source,
        "events_expected": len(runs),
        "events_detected": detected,
        "missed": [{"run_id": run["id"], "observed_at": observed_at(run).isoformat()} for run in missed],
        "false_positives": None,
        "summary": f"{detected} of {len(runs)} imported {runs[0]['technique_id']} observations were detected.",
        "improvements": [
            f"No detection was recorded for the observation at {observed_at(run).isoformat()} ({source}). "
            "Check that its telemetry was collected and that a detection rule covers it, then import a new result."
            for run in missed
        ],
    }
