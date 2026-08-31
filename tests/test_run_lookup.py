from fastapi.testclient import TestClient


def test_run_can_be_retrieved_by_id(client: TestClient):
    created = client.post(
        "/api/runs",
        json={"scenario_id": "service-discovery-observation", "lab_authorized": True},
    )

    response = client.get(f"/api/runs/{created.json()['id']}")

    assert response.status_code == 200
    assert response.json()["scenario_id"] == "service-discovery-observation"
    assert response.json()["telemetry"]["network_activity_performed"] is False
