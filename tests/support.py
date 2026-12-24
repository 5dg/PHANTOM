from fastapi.testclient import TestClient


def observation(technique_id="T1057", triggered=True, observed_at="2026-08-31T12:00:00+00:00"):
    return {"technique_id": technique_id, "detection_triggered": triggered, "observed_at": observed_at}


def import_observations(client: TestClient, *observations: dict, environment: str = "Lab"):
    return client.post(
        "/api/connectors/fixture-import",
        json={
            "lab_authorized": True,
            "source": "approved-export",
            "environment": environment,
            "observations": list(observations),
        },
    )
