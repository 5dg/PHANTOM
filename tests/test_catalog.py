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
