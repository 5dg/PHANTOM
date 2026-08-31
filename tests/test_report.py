from fastapi.testclient import TestClient


def test_report_summarizes_completed_synthetic_runs_and_detection_coverage(client: TestClient):
    client.post(
        "/api/runs",
        json={"scenario_id": "process-discovery", "lab_authorized": True},
    )
    client.post(
        "/api/runs",
        json={"scenario_id": "powershell-observation", "lab_authorized": True},
    )

    response = client.get("/api/reports/latest")

    assert response.status_code == 200
    report = response.json()
    assert report["environment"] == "Research Lab"
    assert report["techniques_tested"] == 2
    assert report["detections_triggered"] == 2
    assert report["coverage"] == 80
    assert report["highest_risk_gap"]["technique_id"] == "T1059.001"
    assert "synthetic telemetry" in report["safety_note"]
