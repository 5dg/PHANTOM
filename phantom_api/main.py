import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from phantom_api.safety import validate_synthetic_catalog
from phantom_api.storage import RunRepository

PROJECT_ROOT = Path(__file__).parents[1]
DASHBOARD_FILE = PROJECT_ROOT / "frontend" / "dashboard" / "index.html"
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "phantom.sqlite3"

SAFE_SCENARIOS = [
    {
        "id": "process-discovery",
        "name": "Process Discovery Visibility",
        "technique_id": "T1057",
        "technique_name": "Process Discovery",
        "category": "Discovery",
        "execution_mode": "synthetic_telemetry",
        "safe": True,
        "coverage_score": 92,
        "description": "Emits a synthetic process-enumeration observation; it does not inspect host processes.",
    },
    {
        "id": "powershell-observation",
        "name": "PowerShell Observation",
        "technique_id": "T1059.001",
        "technique_name": "PowerShell",
        "category": "Execution",
        "execution_mode": "synthetic_telemetry",
        "safe": True,
        "coverage_score": 68,
        "description": "Emits a synthetic script-execution observation; it does not run PowerShell.",
    },
    {
        "id": "system-information-discovery",
        "name": "System Information Discovery Visibility",
        "technique_id": "T1082",
        "technique_name": "System Information Discovery",
        "category": "Discovery",
        "execution_mode": "synthetic_telemetry",
        "safe": True,
        "coverage_score": 84,
        "description": "Emits a synthetic system-information observation; it does not query the host.",
    },
    {
        "id": "network-configuration-observation",
        "name": "Network Configuration Visibility",
        "technique_id": "T1016",
        "technique_name": "System Network Configuration Discovery",
        "category": "Discovery",
        "execution_mode": "synthetic_telemetry",
        "safe": True,
        "coverage_score": 76,
        "description": "Emits a synthetic network-configuration observation; it does not inspect interfaces or create traffic.",
    },
    {
        "id": "service-discovery-observation",
        "name": "Service Discovery Visibility",
        "technique_id": "T1007",
        "technique_name": "System Service Discovery",
        "category": "Discovery",
        "execution_mode": "synthetic_telemetry",
        "safe": True,
        "coverage_score": 55,
        "description": "Emits a synthetic service-discovery observation; it does not enumerate operating-system services.",
    },
]


class RunRequest(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=100)
    lab_authorized: bool = False
    environment: str = Field(default="Research Lab", min_length=2, max_length=120)


class FixtureObservation(BaseModel):
    technique_id: str = Field(min_length=3, max_length=20)
    detection_triggered: bool
    observed_at: datetime


class FixtureImportRequest(BaseModel):
    lab_authorized: bool = False
    source: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    environment: str = Field(default="Research Lab", min_length=2, max_length=120)
    observations: list[FixtureObservation] = Field(min_length=1, max_length=100)


def configured_database_path() -> Path:
    value = os.environ.get("PHANTOM_DATABASE_PATH")
    return Path(value).expanduser() if value else DEFAULT_DATABASE_PATH


def scenario_by_id(scenario_id: str) -> dict[str, Any] | None:
    return next((item for item in SAFE_SCENARIOS if item["id"] == scenario_id), None)


def scenario_by_technique_id(technique_id: str) -> dict[str, Any] | None:
    return next((item for item in SAFE_SCENARIOS if item["technique_id"] == technique_id), None)


def generate_synthetic_run(scenario: dict[str, Any], environment: str) -> dict[str, Any]:
    timestamp = datetime.now(UTC).isoformat()
    return {
        "id": str(uuid4()),
        "scenario_id": scenario["id"],
        "technique_id": scenario["technique_id"],
        "technique_name": scenario["technique_name"],
        "category": scenario["category"],
        "environment": environment.strip(),
        "status": "completed",
        "execution_mode": "synthetic_telemetry",
        "started_at": timestamp,
        "completed_at": timestamp,
        "telemetry": {
            "synthetic": True,
            "host_activity_performed": False,
            "network_activity_performed": False,
            "event_type": "phantom.simulated_observation",
            "source": "PHANTOM simulation engine",
        },
        "detection": {
            "triggered": True,
            "quality": "high" if scenario["coverage_score"] >= 85 else "medium",
            "rule_id": f"PHANTOM-{scenario['technique_id'].replace('.', '-')}",
        },
        "coverage_score": scenario["coverage_score"],
    }


def generate_imported_fixture_run(
    scenario: dict[str, Any],
    observation: FixtureObservation,
    environment: str,
    source: str,
) -> dict[str, Any]:
    coverage_score = scenario["coverage_score"] if observation.detection_triggered else 0
    return {
        "id": str(uuid4()),
        "scenario_id": scenario["id"],
        "technique_id": scenario["technique_id"],
        "technique_name": scenario["technique_name"],
        "category": scenario["category"],
        "environment": environment.strip(),
        "status": "completed",
        "execution_mode": "imported_fixture",
        "started_at": observation.observed_at.isoformat(),
        "completed_at": observation.observed_at.isoformat(),
        "telemetry": {
            "synthetic": False,
            "host_activity_performed": False,
            "network_activity_performed": False,
            "event_type": "phantom.imported_fixture_observation",
            "source": f"Approved fixture import: {source}",
        },
        "detection": {
            "triggered": observation.detection_triggered,
            "quality": "high" if observation.detection_triggered and coverage_score >= 85 else "recorded",
            "rule_id": f"PHANTOM-{scenario['technique_id'].replace('.', '-')}",
        },
        "coverage_score": coverage_score,
    }


def build_report(runs: list[dict[str, Any]]) -> dict[str, Any]:
    coverage = round(sum(run["coverage_score"] for run in runs) / len(runs)) if runs else 0
    detections = sum(1 for run in runs if run["detection"]["triggered"])
    highest_risk_gap = min(runs, key=lambda run: run["coverage_score"], default=None)
    environments = sorted({run["environment"] for run in runs})
    safety_note = (
        "Results include pre-generated fixture telemetry; no host or network activity is performed by PHANTOM."
        if any(run["execution_mode"] == "imported_fixture" for run in runs)
        else "All results are generated from synthetic telemetry; no host or network activity is performed."
    )
    return {
        "environment": environments[0] if len(environments) == 1 else "Multiple research environments",
        "techniques_tested": len({run["technique_id"] for run in runs}),
        "runs_completed": len(runs),
        "detections_triggered": detections,
        "coverage": coverage,
        "highest_risk_gap": (
            {
                "technique_id": highest_risk_gap["technique_id"],
                "technique_name": highest_risk_gap["technique_name"],
                "coverage_score": highest_risk_gap["coverage_score"],
            }
            if highest_risk_gap
            else None
        ),
        "safety_note": safety_note,
    }


def create_app(database_path: Path | str | None = None) -> FastAPI:
    """Create PHANTOM with a configurable local SQLite database."""
    validate_synthetic_catalog(SAFE_SCENARIOS)
    repository = RunRepository(database_path or configured_database_path())
    application = FastAPI(
        title="PHANTOM",
        version="1.0.0",
        description="A safe, synthetic detection-validation platform. PHANTOM never executes host commands.",
    )
    application.state.repository = repository

    @application.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "mode": "synthetic-only"}

    @application.get("/api/scenarios")
    def list_scenarios() -> list[dict[str, Any]]:
        return SAFE_SCENARIOS

    @application.get("/api/runs")
    def list_runs(request: Request, limit: int = 100) -> list[dict[str, Any]]:
        return request.app.state.repository.list_runs(limit=min(max(limit, 1), 200))

    @application.get("/api/runs/{run_id}")
    def get_run(run_id: str, request: Request) -> dict[str, Any]:
        run = request.app.state.repository.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
        return run

    @application.post("/api/runs", status_code=status.HTTP_201_CREATED)
    def create_run(payload: RunRequest, request: Request) -> dict[str, Any]:
        if not payload.lab_authorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Explicit lab authorization is required.",
            )
        scenario = scenario_by_id(payload.scenario_id)
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")

        run = generate_synthetic_run(scenario, payload.environment)
        return request.app.state.repository.record(run)

    @application.post("/api/connectors/fixture-import", status_code=status.HTTP_201_CREATED)
    def import_fixture(payload: FixtureImportRequest, request: Request) -> dict[str, Any]:
        if not payload.lab_authorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Explicit lab authorization is required.",
            )
        scenarios = [scenario_by_technique_id(item.technique_id) for item in payload.observations]
        if any(scenario is None for scenario in scenarios):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more observations use an unsupported technique.",
            )
        imported_runs = [
            request.app.state.repository.record(
                generate_imported_fixture_run(scenario, observation, payload.environment, payload.source)
            )
            for scenario, observation in zip(scenarios, payload.observations, strict=True)
        ]
        return {"imported_count": len(imported_runs), "runs": imported_runs}

    @application.get("/api/reports/latest")
    def latest_report(request: Request) -> dict[str, Any]:
        return build_report(request.app.state.repository.list_runs(limit=200))

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(DASHBOARD_FILE)

    return application


app = create_app()
