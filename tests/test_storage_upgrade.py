import json
import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phantom_api import storage
from phantom_api.main import create_app
from phantom_api.storage import RunRepository
from tests.support import import_observations, observation


def previous_version_record(run_id: str, completed_at: str, mode: str, score: int, triggered: bool) -> dict:
    return {
        "id": run_id,
        "scenario_id": "process-discovery",
        "technique_id": "T1057",
        "technique_name": "Process Discovery",
        "category": "Discovery",
        "environment": "Lab",
        "status": "completed",
        "execution_mode": mode,
        "started_at": completed_at,
        "completed_at": completed_at,
        "telemetry": {"synthetic": mode == "synthetic_telemetry", "source": "Approved fixture import: old"},
        "detection": {"triggered": triggered, "quality": "high", "rule_id": "PHANTOM-T1057"},
        "coverage_score": score,
    }


def write_previous_version_database(path: Path, records: list[dict]) -> None:
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS synthetic_runs "
        "(id TEXT PRIMARY KEY, completed_at TEXT NOT NULL, payload TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_synthetic_runs_completed_at ON synthetic_runs(completed_at DESC)"
    )
    connection.executemany(
        "INSERT INTO synthetic_runs (id, completed_at, payload) VALUES (?, ?, ?)",
        [(r["id"], r["completed_at"], json.dumps(r, sort_keys=True)) for r in records],
    )
    connection.commit()
    connection.close()


def test_previous_version_database_opens_and_sorts_by_instant(tmp_path):
    path = tmp_path / "old.sqlite3"
    imported = "imported_fixture"
    write_previous_version_database(
        path,
        [
            previous_version_record("newest", "2026-01-01T23:00:00-05:00", imported, 92, True),
            previous_version_record("middle", "2026-01-02T01:00:00+00:00", imported, 0, False),
            previous_version_record("no-offset", "2026-01-02T00:30:00", imported, 0, False),
            previous_version_record("extreme", "0001-01-01T00:00:00+05:00", imported, 0, False),
        ],
    )

    client = TestClient(create_app(path))

    assert [r["id"] for r in client.get("/api/runs").json()] == ["newest", "middle", "no-offset", "extreme"]
    entry = client.get("/api/reports/latest").json()["imported"]["techniques"][0]
    assert entry["coverage_score"] == 100
    assert entry["run_ids"] == ["newest"]
    assert entry["observed_at"] == "2026-01-02T04:00:00+00:00"


def test_previous_fixed_scores_stay_in_history_but_are_not_reported_as_coverage(tmp_path):
    path = tmp_path / "old.sqlite3"
    write_previous_version_database(
        path, [previous_version_record("fixed", "2026-09-01T00:00:00+00:00", "synthetic_telemetry", 92, True)]
    )
    client = TestClient(create_app(path))

    history = client.get("/api/runs").json()
    report = client.get("/api/reports/latest").json()

    assert history[0]["coverage_score"] == 92
    assert history[0]["scoring"] == "legacy_fixed_score"
    assert client.get("/api/runs/fixed").json() == history[0]
    assert report["runs_completed"] == 1
    assert report["legacy_fixed_score_records"] == 1
    assert report["detections_triggered"] == 0
    assert report["synthetic"]["techniques"] == []


def test_rows_written_by_a_previous_version_after_the_upgrade_are_sorted_too(tmp_path):
    path = tmp_path / "old.sqlite3"
    RunRepository(path).list_runs()
    write_previous_version_database(
        path,
        [
            previous_version_record("later", "2026-01-01T23:00:00-05:00", "imported_fixture", 0, False),
            previous_version_record("earlier", "2026-01-02T01:00:00+00:00", "imported_fixture", 0, False),
        ],
    )

    assert [r["id"] for r in RunRepository(path).list_runs()] == ["later", "earlier"]


def test_connections_are_closed_after_each_operation(tmp_path, monkeypatch):
    opened = []
    connect = sqlite3.connect

    def tracking_connect(*args, **kwargs):
        opened.append(connect(*args, **{**kwargs, "check_same_thread": False}))
        return opened[-1]

    monkeypatch.setattr(storage.sqlite3, "connect", tracking_connect)
    client = TestClient(create_app(tmp_path / "closed.sqlite3"))
    run = client.post("/api/runs", json={"scenario_id": "process-discovery", "lab_authorized": True}).json()
    client.get("/api/runs")
    client.get(f"/api/runs/{run['id']}")
    client.get("/api/reports/latest")

    assert opened
    for connection in opened:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            connection.execute("SELECT 1")


def test_concurrent_requests_lose_nothing(client: TestClient):
    def write_and_read(index: int) -> list[int]:
        return [
            import_observations(client, *[observation() for _ in range(10)]).status_code,
            client.post("/api/runs", json={"scenario_id": "process-discovery", "lab_authorized": True}).status_code,
            client.get("/api/reports/latest").status_code,
        ]

    with ThreadPoolExecutor(16) as pool:
        statuses = list(pool.map(write_and_read, range(32)))

    assert statuses == [[201, 201, 200]] * 32
    assert client.get("/api/reports/latest").json()["runs_completed"] == 32 * 11


def test_importing_the_application_creates_no_files(tmp_path):
    environment = {key: value for key, value in os.environ.items() if key != "PHANTOM_DATABASE_PATH"}
    environment["PYTHONPATH"] = str(Path(storage.__file__).parents[1])
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import phantom_api.main as m, pathlib; "
            "path = m.app.state.repository.database_path; "
            "assert path == pathlib.Path.cwd() / 'data' / 'phantom.sqlite3', path",
        ],
        cwd=tmp_path,
        env=environment,
        check=True,
    )

    assert list(tmp_path.iterdir()) == []


def test_database_is_created_when_the_server_starts(tmp_path):
    path = tmp_path / "nested" / "phantom.sqlite3"
    application = create_app(path)
    assert not path.exists()

    with TestClient(application):
        assert path.exists()
