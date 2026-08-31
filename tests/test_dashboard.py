from fastapi.testclient import TestClient


def test_dashboard_is_served_with_safety_boundary(client: TestClient):

    response = client.get("/")

    assert response.status_code == 200
    assert "PHANTOM" in response.text
    assert "Synthetic telemetry only" in response.text
