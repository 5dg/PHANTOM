import pytest
from fastapi.testclient import TestClient

MATCH_EVERYTHING = {"any": [{"field": "process.name", "op": "contains", "values": ["e", "p", "s", "a"]}]}


def rule(match: dict, technique_id: str = "T1057", rule_id: str = "caller-rule") -> dict:
    return {"id": rule_id, "technique_id": technique_id, "match": match}


def run(client: TestClient, rules: list[dict] | None = None, scenario_id: str = "process-discovery"):
    payload = {"scenario_id": scenario_id, "lab_authorized": True}
    if rules is not None:
        payload["rules"] = rules
    return client.post("/api/runs", json=payload)


def scenario(client: TestClient, scenario_id: str) -> dict:
    return next(item for item in client.get("/api/scenarios").json() if item["id"] == scenario_id)


def test_every_scenario_carries_events_to_detect_and_benign_lookalikes(client: TestClient):
    for item in client.get("/api/scenarios").json():
        assert {event["expected"] for event in item["events"]} == {"detect", "ignore"}


def test_rule_that_matches_nothing_is_a_miss_with_score_zero(client: TestClient):
    result = run(
        client, [rule({"all": [{"field": "process.name", "op": "equals", "values": ["absent.exe"]}]})]
    ).json()

    assert result["detection"]["triggered"] is False
    assert result["detection"]["status"] == "missed"
    assert result["coverage_score"] == 0
    assert result["evaluation"]["hits"] == []
    assert len(result["evaluation"]["misses"]) == result["evaluation"]["events_expected"]
    assert "caller-rule matched no event" in " ".join(result["evaluation"]["improvements"])


def test_rule_that_alerts_on_everything_gains_no_score(client: TestClient):
    result = run(client, [rule(MATCH_EVERYTHING)]).json()

    assert result["detection"]["triggered"] is True
    assert result["detection"]["status"] == "noisy"
    assert result["evaluation"]["misses"] == []
    assert len(result["evaluation"]["false_positives"]) == result["evaluation"]["benign_events"]
    assert result["coverage_score"] == 0


def test_precise_rules_reach_one_hundred(client: TestClient):
    events = scenario(client, "service-discovery-observation")["events"]
    wanted = [e["fields"]["process.command_line"] for e in events if e["expected"] == "detect"]
    result = run(
        client,
        [rule({"all": [{"field": "process.command_line", "op": "equals", "values": wanted}]}, "T1007")],
        "service-discovery-observation",
    ).json()

    assert result["detection"]["status"] == "detected"
    assert result["coverage_score"] == 100


def test_score_is_hit_rate_times_quiet_rate(client: TestClient):
    for item in client.get("/api/scenarios").json():
        result = run(client, scenario_id=item["id"]).json()
        evaluation = result["evaluation"]
        expected = (
            100
            * evaluation["events_detected"]
            / evaluation["events_expected"]
            * (evaluation["benign_events"] - len(evaluation["false_positives"]))
            / evaluation["benign_events"]
        )
        assert result["coverage_score"] == int(expected + 0.5)
        assert item["coverage_score"] == result["coverage_score"]


def test_baseline_rules_are_public_and_give_the_same_result_when_supplied(client: TestClient):
    baseline = client.get("/api/rules/baseline").json()

    for item in client.get("/api/scenarios").json():
        default = run(client, scenario_id=item["id"]).json()
        supplied = run(client, baseline, item["id"]).json()
        assert default["evaluation"]["rule_set"] == "baseline"
        assert supplied["evaluation"]["rule_set"] == "caller"
        assert supplied["coverage_score"] == default["coverage_score"]
        assert supplied["evaluation"]["rules_sha256"] == default["evaluation"]["rules_sha256"]


def test_rules_for_other_techniques_are_ignored_and_named(client: TestClient):
    result = run(client, [rule(MATCH_EVERYTHING, "T1082")]).json()

    assert result["detection"]["triggered"] is False
    assert result["detection"]["rule_id"] is None
    assert result["evaluation"]["ignored_rules"] == ["caller-rule"]
    assert "No supplied rule covers T1057" in result["evaluation"]["summary"]


def test_parent_technique_rule_covers_its_sub_technique_but_not_the_reverse(client: TestClient):
    parent = run(client, [rule(MATCH_EVERYTHING, "T1059")], "powershell-observation").json()
    sub_technique = run(client, [rule(MATCH_EVERYTHING, "T1057.001")]).json()

    assert parent["detection"]["triggered"] is True
    assert sub_technique["detection"]["triggered"] is False


def test_exclusions_remove_false_positives_and_ignore_case(client: TestClient):
    noisy = {"all": [{"field": "process.name", "op": "equals", "values": ["TASKLIST.EXE"]}]}
    quiet = {**noisy, "none": [{"field": "process.parent.name", "op": "starts_with", "values": ["Monitoring-"]}]}

    assert len(run(client, [rule(noisy)]).json()["evaluation"]["false_positives"]) == 1
    assert run(client, [rule(quiet)]).json()["evaluation"]["false_positives"] == []


def test_explanation_names_missed_events_and_what_separates_false_positives(client: TestClient):
    evaluation = run(
        client, [rule({"all": [{"field": "process.name", "op": "equals", "values": ["tasklist.exe"]}]})]
    ).json()["evaluation"]
    advice = " ".join(evaluation["improvements"])

    for miss in evaluation["misses"]:
        assert miss["description"] in advice
    assert "j.doe" not in advice
    assert "process.parent.name" in advice
    assert "monitoring-agent.exe" in advice


CONDITION = {"field": "process.name", "op": "equals", "values": ["a"]}


@pytest.mark.parametrize(
    "rules",
    [
        [],
        [rule({})],
        [rule({"none": [CONDITION]})],
        [rule({"all": [{**CONDITION, "op": "regex"}]})],
        [rule({"all": [{**CONDITION, "field": "process.nmae"}]})],
        [rule({"all": [{**CONDITION, "values": []}]})],
        [rule({"all": [{**CONDITION, "values": [""]}]})],
        [rule({"all": [{**CONDITION, "values": [1]}]})],
        [rule({"all": [{**CONDITION, "values": ["a" * 201]}]})],
        [rule({"all": [{**CONDITION, "values": ["a"] * 21}]})],
        [rule({"all": [CONDITION] * 11})],
        [rule({"all": [CONDITION], "unless": [CONDITION]})],
        [rule({"all": [CONDITION]}, "T10570")],
        [rule({"all": [CONDITION]}, "T1057\n")],
        [rule({"all": [CONDITION]}, rule_id="has space")],
        [{**rule({"all": [CONDITION]}), "script": "x"}],
        [rule({"all": [CONDITION]}), rule({"all": [CONDITION]})],
        [rule({"all": [CONDITION]}, rule_id=f"r{n}") for n in range(21)],
        [rule({"all": [{**CONDITION, "values": ["a"] * 20}] * 10}, rule_id=f"r{n}") for n in range(3)],
    ],
)
def test_malformed_or_oversized_rules_are_rejected_and_nothing_is_stored(client: TestClient, rules):
    assert run(client, rules).status_code == 422
    assert client.get("/api/runs").json() == []
