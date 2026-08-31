from fastapi.testclient import TestClient


def test_authorized_fixture_connector_imports_pre_generated_observations_without_execution(
    client: TestClient,
):
    response = client.post(
        "/api/connectors/fixture-import",
        json={
            "lab_authorized": True,
            "source": "approved-edr-export",
            "environment": "Authorized Lab",
            "observations": [
                {
                    "technique_id": "T1057",
                    "detection_triggered": False,
                    "observed_at": "2026-08-31T12:00:00+00:00",
                }
            ],
        },
    )

    assert response.status_code == 201
    imported = response.json()
    assert imported["imported_count"] == 1
    assert imported["runs"][0]["execution_mode"] == "imported_fixture"
    assert imported["runs"][0]["telemetry"]["synthetic"] is False
    assert imported["runs"][0]["telemetry"]["host_activity_performed"] is False
    assert imported["runs"][0]["telemetry"]["network_activity_performed"] is False
    assert imported["runs"][0]["detection"]["triggered"] is False
    assert imported["runs"][0]["coverage_score"] == 0
