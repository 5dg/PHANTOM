from fastapi.testclient import TestClient


def test_authorized_run_generates_only_synthetic_telemetry_and_score(client: TestClient):

    response = client.post(
        "/api/runs",
        json={"scenario_id": "process-discovery", "lab_authorized": True},
    )

    assert response.status_code == 201
    run = response.json()
    assert run["scenario_id"] == "process-discovery"
    assert run["status"] == "completed"
    assert run["execution_mode"] == "synthetic_telemetry"
    assert run["telemetry"]["synthetic"] is True
    assert run["telemetry"]["host_activity_performed"] is False
    assert run["detection"]["triggered"] is True
    assert run["evaluation"]["events_detected"] == 3
    assert run["evaluation"]["events_expected"] == 4
    assert run["evaluation"]["false_positives"] == []
    assert run["coverage_score"] == 75
