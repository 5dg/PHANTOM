import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from phantom_api.catalog import SAFE_SCENARIOS, scenario_by_id, scenario_by_technique_id
from phantom_api.evaluator import evaluate_scenario
from phantom_api.reporting import build_report, label_scoring
from phantom_api.rules import BASELINE_RULES, DetectionRule, RuleSet, TechniqueId
from phantom_api.safety import validate_scenario_events, validate_synthetic_catalog
from phantom_api.storage import RunRepository
from phantom_api.timestamps import is_future, to_utc

DEFAULT_DATABASE_PATH = Path("data") / "phantom.sqlite3"


def require_utc_representable(value: datetime) -> datetime:
    to_utc(value)
    return value


EnvironmentLabel = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
]


class RunRequest(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=100)
    lab_authorized: bool = False
    environment: EnvironmentLabel = "Research Lab"
    rules: RuleSet | None = None


class FixtureObservation(BaseModel):
    technique_id: TechniqueId
    detection_triggered: bool
    observed_at: Annotated[datetime, AfterValidator(require_utc_representable)]


class FixtureImportRequest(BaseModel):
    lab_authorized: bool = False
    source: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    environment: EnvironmentLabel = "Research Lab"
    observations: list[FixtureObservation] = Field(min_length=1, max_length=100)


def configured_database_path() -> Path:
    value = os.environ.get("PHANTOM_DATABASE_PATH")
    return Path(value).expanduser() if value else DEFAULT_DATABASE_PATH


def quality_label(score: int) -> str:
    if score >= 85:
        return "high"
    return "medium" if score >= 50 else "low"


def generate_synthetic_run(
    scenario: dict[str, Any], environment: str, caller_rules: list[DetectionRule] | None
) -> dict[str, Any]:
    timestamp = datetime.now(UTC).isoformat()
    evaluation = (
        evaluate_scenario(scenario, caller_rules, "caller")
        if caller_rules
        else evaluate_scenario(scenario, BASELINE_RULES, "baseline")
    )
    detection_status = evaluation.pop("status")
    score = evaluation.pop("score")
    fired_rule_ids = sorted({rule_id for hit in evaluation["hits"] for rule_id in hit["rule_ids"]})
    reported_rules = fired_rule_ids or evaluation["rules_evaluated"]
    return {
        "id": str(uuid4()),
        "scenario_id": scenario["id"],
        "technique_id": scenario["technique_id"],
        "technique_name": scenario["technique_name"],
        "category": scenario["category"],
        "environment": environment,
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
            "triggered": bool(evaluation["hits"]),
            "status": detection_status,
            "quality": quality_label(score),
            "rule_id": reported_rules[0] if reported_rules else None,
            "triggered_rule_ids": fired_rule_ids,
        },
        "coverage_score": score,
        "scoring": "rule_evaluation",
        "evaluation": evaluation,
    }


def generate_imported_fixture_run(
    observation: FixtureObservation,
    environment: str,
    source: str,
    import_id: str,
) -> dict[str, Any]:
    scenario = scenario_by_technique_id(observation.technique_id) or {}
    observed_at = to_utc(observation.observed_at).isoformat()
    return {
        "id": str(uuid4()),
        "import_id": import_id,
        "scenario_id": scenario.get("id"),
        "technique_id": observation.technique_id,
        "technique_name": scenario.get("technique_name"),
        "technique_in_catalog": bool(scenario),
        "category": scenario.get("category"),
        "environment": environment,
        "status": "completed",
        "execution_mode": "imported_fixture",
        "started_at": observed_at,
        "completed_at": observed_at,
        "telemetry": {
            "synthetic": False,
            "host_activity_performed": False,
            "network_activity_performed": False,
            "event_type": "phantom.imported_fixture_observation",
            "source": f"Approved fixture import: {source}",
            "observed_at_supplied": observation.observed_at.isoformat(),
        },
        "detection": {
            "triggered": observation.detection_triggered,
            "status": "detected" if observation.detection_triggered else "missed",
            "quality": "high" if observation.detection_triggered else "recorded",
            "rule_id": f"PHANTOM-{observation.technique_id.replace('.', '-')}",
        },
        "coverage_score": 100 if observation.detection_triggered else 0,
        "scoring": "imported_observation",
    }


def import_warnings(observations: list[FixtureObservation], now: datetime) -> list[str]:
    without_offset = sum(1 for item in observations if item.observed_at.tzinfo is None)
    in_future = sum(1 for item in observations if is_future(to_utc(item.observed_at), now))
    warnings = []
    if without_offset:
        warnings.append(f"{without_offset} observation(s) had no UTC offset and were read as UTC.")
    if in_future:
        warnings.append(
            f"{in_future} observation(s) are dated in the future; they are stored but stay out of "
            "the report's current results until that time."
        )
    return warnings


def require_lab_authorization(lab_authorized: bool) -> None:
    if not lab_authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit lab authorization is required.",
        )


async def describe_invalid_request(request: Request, error: RequestValidationError) -> Response:
    try:
        return await request_validation_exception_handler(request, error)
    except ValueError:
        printable = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
        return Response(
            json.dumps({"detail": printable}),
            status_code=422,
            media_type="application/json",
        )


def catalog_with_baseline_scores() -> list[dict[str, Any]]:
    return [
        {**scenario, "coverage_score": evaluate_scenario(scenario, BASELINE_RULES, "baseline")["score"]}
        for scenario in SAFE_SCENARIOS
    ]


def create_app(database_path: Path | str | None = None) -> FastAPI:
    """Create PHANTOM with a configurable local SQLite database."""
    validate_synthetic_catalog(SAFE_SCENARIOS)
    validate_scenario_events(SAFE_SCENARIOS)
    repository = RunRepository(database_path or configured_database_path())
    scenarios = catalog_with_baseline_scores()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        repository.initialize()
        yield

    application = FastAPI(
        title="PHANTOM",
        version="1.0.0",
        description="A safe, synthetic detection-validation platform. PHANTOM never executes host commands.",
        lifespan=lifespan,
    )
    application.state.repository = repository
    application.add_exception_handler(RequestValidationError, describe_invalid_request)

    @application.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "mode": "synthetic-only"}

    @application.get("/api/scenarios")
    def list_scenarios() -> list[dict[str, Any]]:
        return scenarios

    @application.get("/api/rules/baseline")
    def list_baseline_rules() -> list[DetectionRule]:
        return BASELINE_RULES

    @application.get("/api/runs")
    def list_runs(
        request: Request, limit: int = 100, offset: Annotated[int, Query(ge=0, le=2**31)] = 0
    ) -> list[dict[str, Any]]:
        runs = request.app.state.repository.list_runs(limit=min(max(limit, 1), 200), offset=offset)
        return [label_scoring(run) for run in runs]

    @application.get("/api/runs/{run_id}")
    def get_run(run_id: str, request: Request) -> dict[str, Any]:
        run = request.app.state.repository.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
        return label_scoring(run)

    @application.post("/api/runs", status_code=status.HTTP_201_CREATED)
    def create_run(payload: RunRequest, request: Request) -> dict[str, Any]:
        require_lab_authorization(payload.lab_authorized)
        scenario = scenario_by_id(payload.scenario_id)
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")

        run = generate_synthetic_run(scenario, payload.environment, payload.rules)
        return request.app.state.repository.record(run)

    @application.post("/api/connectors/fixture-import", status_code=status.HTTP_201_CREATED)
    def import_fixture(payload: FixtureImportRequest, request: Request) -> dict[str, Any]:
        require_lab_authorization(payload.lab_authorized)
        import_id = str(uuid4())
        runs = request.app.state.repository.record_all(
            [
                generate_imported_fixture_run(item, payload.environment, payload.source, import_id)
                for item in payload.observations
            ]
        )
        return {
            "import_id": import_id,
            "imported_count": len(runs),
            "warnings": import_warnings(payload.observations, datetime.now(UTC)),
            "runs": runs,
        }

    @application.get("/api/reports/latest")
    def latest_report(request: Request) -> dict[str, Any]:
        return build_report(request.app.state.repository.iter_all_runs(), datetime.now(UTC))

    return application


app = create_app()
