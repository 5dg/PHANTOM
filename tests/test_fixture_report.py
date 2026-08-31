from fastapi.testclient import TestClient


def test_report_discloses_when_pre_generated_fixture_data_is_present(client: TestClient):
    client.post(
        "/api/connectors/fixture-import",
        json={
            "lab_authorized": True,
            "source": "approved-edr-export",
            "environment": "Authorized Lab",
            "observations": [
                {
                    "technique_id": "T1057",
                    "detection_triggered": True,
                    "observed_at": "2026-08-31T12:00:00+00:00",
                }
            ],
        },
    )

    report = client.get("/api/reports/latest").json()

    assert "pre-generated fixture" in report["safety_note"]
    assert "no host or network activity" in report["safety_note"]
