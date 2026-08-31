from fastapi.testclient import TestClient

from phantom_api.main import create_app


def test_app_factory_uses_configured_database_for_durable_api_runs(tmp_path):
    database_path = tmp_path / "portfolio-demo.sqlite3"
    first_client = TestClient(create_app(database_path))

    created = first_client.post(
        "/api/runs",
        json={"scenario_id": "process-discovery", "lab_authorized": True},
    )

    second_client = TestClient(create_app(database_path))
    history = second_client.get("/api/runs")

    assert created.status_code == 201
    assert history.status_code == 200
    assert [run["id"] for run in history.json()] == [created.json()["id"]]
