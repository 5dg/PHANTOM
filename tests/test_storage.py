from phantom_api.storage import RunRepository


def test_repository_persists_synthetic_runs_across_instances(tmp_path):
    database_path = tmp_path / "phantom.sqlite3"
    first_repository = RunRepository(database_path)
    first_repository.record(
        {
            "id": "run-001",
            "scenario_id": "process-discovery",
            "technique_id": "T1057",
            "technique_name": "Process Discovery",
            "status": "completed",
            "execution_mode": "synthetic_telemetry",
            "started_at": "2026-08-31T00:00:00+00:00",
            "completed_at": "2026-08-31T00:00:00+00:00",
            "telemetry": {"synthetic": True, "host_activity_performed": False},
            "detection": {"triggered": True, "quality": "high"},
            "coverage_score": 92,
        }
    )

    reloaded_repository = RunRepository(database_path)

    assert reloaded_repository.list_runs() == [
        {
            "id": "run-001",
            "scenario_id": "process-discovery",
            "technique_id": "T1057",
            "technique_name": "Process Discovery",
            "status": "completed",
            "execution_mode": "synthetic_telemetry",
            "started_at": "2026-08-31T00:00:00+00:00",
            "completed_at": "2026-08-31T00:00:00+00:00",
            "telemetry": {"synthetic": True, "host_activity_performed": False},
            "detection": {"triggered": True, "quality": "high"},
            "coverage_score": 92,
        }
    ]
