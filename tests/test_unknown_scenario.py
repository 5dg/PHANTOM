from fastapi.testclient import TestClient


def test_run_history_returns_newest_completed_synthetic_run_first(client: TestClient):
    first = client.post(
        "/api/runs",
        json={"scenario_id": "process-discovery", "lab_authorized": True},
    ).json()
    second = client.post(
        "/api/runs",
        json={"scenario_id": "system-information-discovery", "lab_authorized": True},
    ).json()

    response = client.get("/api/runs")

    assert response.status_code == 200
    assert [run["id"] for run in response.json()] == [second["id"], first["id"]]
