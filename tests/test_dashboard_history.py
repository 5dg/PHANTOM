from fastapi.testclient import TestClient


def test_dashboard_offers_environment_label_and_persistent_run_history(client: TestClient):
    response = client.get("/")

    assert response.status_code == 200
    assert "Environment label" in response.text
    assert "Recent synthetic runs" in response.text
    assert "/api/runs" in response.text
