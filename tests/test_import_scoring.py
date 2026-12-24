import sqlite3

import pytest
from fastapi.testclient import TestClient

from phantom_api.main import create_app
from tests.support import import_observations, observation


@pytest.mark.parametrize("technique_id", ["T1057", "T1007", "T1059.001", "T1110", "T1110.003"])
def test_detected_import_scores_one_hundred_for_any_technique(client: TestClient, technique_id):
    imported = import_observations(client, observation(technique_id)).json()["runs"][0]

    assert imported["coverage_score"] == 100
    assert imported["technique_id"] == technique_id


def test_technique_outside_the_catalog_has_no_invented_name(client: TestClient):
    outside, inside = import_observations(
        client, observation("T1110", False), observation("T1057")
    ).json()["runs"]

    assert outside["technique_name"] is None
    assert outside["scenario_id"] is None
    assert outside["technique_in_catalog"] is False
    assert inside["technique_name"] == "Process Discovery"
    assert inside["technique_in_catalog"] is True
    gap = client.get("/api/reports/latest").json()["highest_risk_gap"]
    assert gap["technique_id"] == "T1110"
    assert gap["technique_name"] is None


@pytest.mark.parametrize("technique_id", ["1057", "T105", "T10570", "T1057.1", "t1057", "T1057\n", "T１０５７"])
def test_malformed_technique_ids_are_rejected(client: TestClient, technique_id):
    assert import_observations(client, observation(technique_id)).status_code == 422


def test_times_are_stored_in_utc_and_the_supplied_time_is_kept(client: TestClient):
    imported = import_observations(client, observation(observed_at="2026-01-01T23:00:00-05:00")).json()["runs"][0]

    assert imported["completed_at"] == "2026-01-02T04:00:00+00:00"
    assert imported["telemetry"]["observed_at_supplied"] == "2026-01-01T23:00:00-05:00"


def test_time_without_offset_is_read_as_utc_with_a_warning(client: TestClient):
    body = import_observations(client, observation(observed_at="2026-01-01T23:00:00")).json()

    assert body["runs"][0]["completed_at"] == "2026-01-01T23:00:00+00:00"
    assert "no UTC offset" in body["warnings"][0]


def test_history_is_ordered_by_instant_across_offsets(client: TestClient):
    import_observations(
        client,
        observation("T1057", observed_at="2027-01-01T23:00:00-05:00"),
        observation("T1007", observed_at="2027-01-02T01:00:00Z"),
        observation("T1082", observed_at="2027-01-02T01:00:00.5+00:00"),
    )

    assert [r["technique_id"] for r in client.get("/api/runs").json()] == ["T1057", "T1082", "T1007"]


@pytest.mark.parametrize("observed_at", ["9999-12-31T23:59:59-05:00", "0001-01-01T00:00:00+05:00"])
def test_times_that_cannot_be_expressed_in_utc_are_rejected(client: TestClient, observed_at):
    assert import_observations(client, observation(observed_at=observed_at)).status_code == 422


def test_import_is_all_or_nothing(tmp_path):
    database_path = tmp_path / "atomic.sqlite3"
    client = TestClient(create_app(database_path), raise_server_exceptions=False)
    assert client.get("/api/runs").json() == []
    connection = sqlite3.connect(database_path)
    connection.execute(
        "CREATE TRIGGER fail_third BEFORE INSERT ON synthetic_runs "
        "WHEN (SELECT COUNT(*) FROM synthetic_runs) >= 2 BEGIN SELECT RAISE(ABORT, 'disk trouble'); END"
    )
    connection.commit()
    connection.close()

    response = import_observations(client, *[observation() for _ in range(5)])

    assert response.status_code == 500
    assert client.get("/api/runs").json() == []


def test_blank_environment_is_rejected(client: TestClient):
    assert import_observations(client, observation(), environment="   ").status_code == 422


@pytest.mark.parametrize(
    "extra", [b'"environment":"Lab \\ud800"', b'"environment":NaN', b'"rules":[{"\\ud800":1}]']
)
def test_text_that_cannot_be_encoded_is_rejected_without_breaking_history(tmp_path, extra):
    client = TestClient(create_app(tmp_path / "text.sqlite3"), raise_server_exceptions=False)
    response = client.post(
        "/api/runs",
        content=b'{"scenario_id":"process-discovery","lab_authorized":true,' + extra + b"}",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422
    assert client.get("/api/runs").status_code == 200
