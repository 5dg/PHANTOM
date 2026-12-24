from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.support import import_observations, observation


def report(client: TestClient) -> dict:
    return client.get("/api/reports/latest").json()


def synthetic_run(client: TestClient, environment="Lab", rules=None, scenario_id="process-discovery"):
    payload = {"scenario_id": scenario_id, "lab_authorized": True, "environment": environment}
    if rules:
        payload["rules"] = rules
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 201
    return response.json()


def rule_equal_to(client: TestClient, scenario_id: str) -> list[dict]:
    scenario = next(s for s in client.get("/api/scenarios").json() if s["id"] == scenario_id)
    lines = [e["fields"]["process.command_line"] for e in scenario["events"] if e["expected"] == "detect"]
    return [
        {
            "id": "exact",
            "technique_id": scenario["technique_id"],
            "match": {"all": [{"field": "process.command_line", "op": "equals", "values": lines}]},
        }
    ]


def test_later_success_replaces_an_old_miss_and_history_is_kept(client: TestClient):
    import_observations(client, observation(triggered=False, observed_at="2026-01-01T00:00:00Z"))
    assert report(client)["highest_risk_gap"]["coverage_score"] == 0

    import_observations(client, observation(triggered=True, observed_at="2026-02-01T00:00:00Z"))

    current = report(client)
    assert current["highest_risk_gap"] is None
    assert current["coverage"] == 100
    assert current["runs_completed"] == 2
    entry = current["imported"]["techniques"][0]
    assert entry["status"] == "detected"
    assert entry["records_in_history"] == 2
    assert len(client.get("/api/runs").json()) == 2


def test_latest_follows_observation_time_not_import_order(client: TestClient):
    import_observations(client, observation(triggered=False, observed_at="2026-03-01T01:00:00+02:00"))
    import_observations(client, observation(triggered=True, observed_at="2026-02-28T22:30:00Z"))

    assert report(client)["imported"]["techniques"][0]["status"] == "missed"


def test_new_import_wins_when_observation_times_are_equal(client: TestClient):
    import_observations(client, observation(triggered=False))
    import_observations(client, observation(triggered=True))

    assert report(client)["imported"]["techniques"][0]["status"] == "detected"


def test_observations_from_one_exercise_in_one_import_are_judged_together(client: TestClient):
    import_observations(
        client,
        observation(triggered=False, observed_at="2026-05-01T09:00:00Z"),
        observation(triggered=True, observed_at="2026-05-01T09:05:00Z"),
        observation(triggered=True, observed_at="2026-05-01T09:10:00Z"),
        observation(triggered=False, observed_at="2026-01-01T09:10:00Z"),
    )

    entry = report(client)["imported"]["techniques"][0]
    assert entry["status"] == "partial"
    assert entry["coverage_score"] == 67
    assert entry["events_expected"] == 3
    assert [miss["observed_at"] for miss in entry["missed"]] == ["2026-05-01T09:00:00+00:00"]


def test_environments_are_reported_separately(client: TestClient):
    import_observations(client, observation(triggered=False), environment="Site A")
    import_observations(client, observation(triggered=True), environment="Site B")

    result = report(client)
    assert {(e["environment"], e["status"]) for e in result["imported"]["techniques"]} == {
        ("Site A", "missed"),
        ("Site B", "detected"),
    }
    assert result["highest_risk_gap"]["environment"] == "Site A"
    assert result["techniques_tested"] == 1


def test_synthetic_success_does_not_hide_an_imported_miss(client: TestClient):
    import_observations(client, observation(triggered=False))
    synthetic_run(client, rules=rule_equal_to(client, "process-discovery"))

    result = report(client)
    assert result["synthetic"]["coverage"] == 100
    assert result["imported"]["coverage"] == 0
    assert result["highest_risk_gap"]["evidence"] == "imported"
    assert "does not show" in result["synthetic"]["note"]
    assert "production" in result["synthetic"]["note"]


def test_synthetic_entry_lists_misses_false_positives_and_improvements(client: TestClient):
    run = synthetic_run(client, scenario_id="powershell-observation")

    entry = report(client)["synthetic"]["techniques"][0]
    assert entry["missed"] == run["evaluation"]["misses"] != []
    assert entry["false_positives"] == run["evaluation"]["false_positives"] != []
    assert entry["improvements"] == run["evaluation"]["improvements"] != []
    assert entry["run_ids"] == [run["id"]]


def test_imported_entry_says_false_positives_are_unknown(client: TestClient):
    import_observations(client, observation())

    entry = report(client)["imported"]["techniques"][0]
    assert entry["false_positives"] is None
    assert "false positives" in report(client)["imported"]["note"]


def test_report_covers_more_than_two_hundred_records(client: TestClient):
    import_observations(client, observation("T1007", False, "2025-01-01T00:00:00Z"))
    for _ in range(3):
        import_observations(client, *[observation("T1057", True) for _ in range(100)])

    result = report(client)
    assert result["runs_completed"] == 301
    assert result["detections_triggered"] == 300
    assert result["techniques_tested"] == 2
    assert result["highest_risk_gap"]["technique_id"] == "T1007"
    oldest = client.get("/api/runs", params={"limit": 200, "offset": 300}).json()
    assert [run["technique_id"] for run in oldest] == ["T1007"]


def test_future_observation_is_kept_but_never_current(client: TestClient):
    future = (datetime.now(UTC) + timedelta(days=4000)).isoformat()
    body = import_observations(client, observation(triggered=True, observed_at=future)).json()
    assert "in the future" in body["warnings"][0]

    import_observations(client, observation(triggered=False))

    result = report(client)
    assert result["imported"]["techniques"][0]["status"] == "missed"
    assert result["future_dated_records"] == 1
    assert result["runs_completed"] == 2


def test_empty_report_makes_no_claims(client: TestClient):
    result = report(client)

    assert result["environment"] == "No recorded environment"
    assert result["highest_risk_gap"] is None
    assert result["synthetic"]["coverage"] is None
    assert result["imported"]["coverage"] is None
