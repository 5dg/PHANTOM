import hashlib
import json
from typing import Any

from phantom_api.rules import DetectionRule

FREE_TEXT_FIELDS = {"process.command_line", "script.text"}
INCIDENTAL_FIELDS = {"event.category", "host.os", "user.name"}


def percentage(numerator: int, denominator: int) -> int:
    return (200 * numerator + denominator) // (2 * denominator)


def average(scores: list[int]) -> int:
    return percentage(sum(scores), 100 * len(scores))


def detection_status(detected: int, expected: int, false_positives: int) -> str:
    if detected == 0:
        return "missed"
    if detected < expected:
        return "partial"
    return "noisy" if false_positives else "detected"


def evaluate_scenario(
    scenario: dict[str, Any], rules: list[DetectionRule], rule_set: str
) -> dict[str, Any]:
    technique_id = scenario["technique_id"]
    applicable = [rule for rule in rules if rule.covers(technique_id)]
    matches = [
        (event, [rule.id for rule in applicable if rule.matches(event["fields"])])
        for event in scenario["events"]
    ]
    malicious = [(event, rule_ids) for event, rule_ids in matches if event["expected"] == "detect"]
    benign = [(event, rule_ids) for event, rule_ids in matches if event["expected"] == "ignore"]
    hits = [describe_match(event, rule_ids) for event, rule_ids in malicious if rule_ids]
    misses = [describe_miss(event) for event, rule_ids in malicious if not rule_ids]
    false_positives = [
        {**describe_match(event, rule_ids), "distinguishing_fields": distinguishing_fields(event, malicious)}
        for event, rule_ids in benign
        if rule_ids
    ]
    fired = {rule_id for _, rule_ids in matches for rule_id in rule_ids}
    silent = [rule.id for rule in applicable if rule.id not in fired]

    if applicable:
        summary = (
            f"{len(hits)} of {len(malicious)} synthetic {technique_id} events were detected and "
            f"{len(false_positives)} of {len(benign)} benign lookalikes raised an alert."
        )
    else:
        summary = f"No supplied rule covers {technique_id}, so none of its {len(malicious)} events were detected."

    return {
        "rule_set": rule_set,
        "rules_sha256": rules_digest(applicable),
        "rules_evaluated": [rule.id for rule in applicable],
        "ignored_rules": [rule.id for rule in rules if rule not in applicable],
        "events_expected": len(malicious),
        "events_detected": len(hits),
        "benign_events": len(benign),
        "status": detection_status(len(hits), len(malicious), len(false_positives)),
        "score": percentage(
            len(hits) * (len(benign) - len(false_positives)), len(malicious) * len(benign)
        ),
        "hits": hits,
        "misses": misses,
        "false_positives": false_positives,
        "summary": summary,
        "improvements": suggest_improvements(technique_id, misses, false_positives, silent, bool(applicable)),
    }


def rules_digest(rules: list[DetectionRule]) -> str:
    canonical = json.dumps([rule.model_dump() for rule in rules], sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def describe_match(event: dict[str, Any], rule_ids: list[str]) -> dict[str, Any]:
    return {"event_id": event["id"], "description": event["description"], "rule_ids": rule_ids}


def describe_miss(event: dict[str, Any]) -> dict[str, Any]:
    return {"event_id": event["id"], "description": event["description"], "fields": event["fields"]}


def distinguishing_fields(
    event: dict[str, Any], malicious: list[tuple[dict[str, Any], list[str]]]
) -> dict[str, str]:
    unique = {
        field: value
        for field, value in event["fields"].items()
        if all(other["fields"].get(field) != value for other, _ in malicious)
    }
    context = {field: value for field, value in unique.items() if field not in FREE_TEXT_FIELDS}
    return context or unique


def behavior_fields(fields: dict[str, str]) -> dict[str, str]:
    return {field: value for field, value in fields.items() if field not in INCIDENTAL_FIELDS}


def format_fields(fields: dict[str, str]) -> str:
    return ", ".join(f"{field} = {value}" for field, value in fields.items())


def suggest_improvements(
    technique_id: str,
    misses: list[dict[str, Any]],
    false_positives: list[dict[str, Any]],
    silent_rules: list[str],
    any_applicable: bool,
) -> list[str]:
    suggestions = [] if any_applicable else [f"Add a rule with technique_id {technique_id}."]
    suggestions += [
        f"Missed: {miss['description']}. Extend a rule to match behavior such as "
        f"{format_fields(behavior_fields(miss['fields']))}."
        for miss in misses
    ]
    suggestions += [
        f"False positive from {', '.join(alert['rule_ids'])}: {alert['description']}. "
        f"Unlike the events to detect, it has {format_fields(alert['distinguishing_fields'])}."
        for alert in false_positives
    ]
    suggestions += [f"Rule {rule_id} matched no event in this scenario." for rule_id in silent_rules]
    return suggestions
