from fastapi.testclient import TestClient


def test_run_requires_explicit_lab_authorization(client: TestClient):

    response = client.post("/api/runs", json={"scenario_id": "process-discovery"})

    assert response.status_code == 403
    assert response.json()["detail"] == "Explicit lab authorization is required."
