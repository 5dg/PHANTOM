from fastapi.testclient import TestClient


def test_catalog_lists_only_safe_synthetic_scenarios(client: TestClient):

    response = client.get("/api/scenarios")

    assert response.status_code == 200
    scenarios = response.json()
    assert len(scenarios) >= 3
    assert {scenario["technique_id"] for scenario in scenarios} >= {
        "T1057",
        "T1059.001",
        "T1082",
    }
    assert all(scenario["execution_mode"] == "synthetic_telemetry" for scenario in scenarios)
    assert all(scenario["safe"] is True for scenario in scenarios)


def test_documented_baseline_scores_are_the_computed_ones(client: TestClient):
    scores = {item["technique_id"]: item["coverage_score"] for item in client.get("/api/scenarios").json()}

    assert scores == {"T1057": 75, "T1059.001": 50, "T1082": 67, "T1016": 60, "T1007": 33}
