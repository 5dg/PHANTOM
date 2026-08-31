# PHANTOM

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Safety](https://img.shields.io/badge/mode-non--executing-55D59E)
![License](https://img.shields.io/badge/license-MIT-9D73FF)

**PHANTOM** is a safe-by-design detection-validation platform for purple-team workflows. It maps MITRE ATT&CK techniques to deterministic synthetic telemetry and **approved, pre-generated telemetry fixtures**, stores local run history, and surfaces coverage gaps through a responsive dashboard and documented API.

> **No live adversary activity.** PHANTOM never executes commands, inspects host state, enumerates processes or services, queries system information, creates network traffic, or connects to endpoint/security tools. Dashboard runs are synthetic; the optional fixture connector accepts analyst-supplied, pre-generated JSON only and never retrieves or triggers telemetry itself.

## Why it exists

Security programs need a credible way to demonstrate that detection workflows, scoring, reporting, and analyst UX work before they connect to higher-trust data sources. PHANTOM is a portfolio-quality foundation for that product problem while retaining a strict, auditable safety boundary.

## Highlights

- **Five MITRE-mapped scenarios** across discovery and execution concepts
- **Explicit authorization gate** required on every run
- **Synthetic-only evidence** that explicitly declares no host or network activity
- **Persistent local history** using SQLite, configurable through `PHANTOM_DATABASE_PATH`
- **Coverage reports** with technique count, execution count, detection total, average coverage, and highest-risk gap
- **Responsive dashboard** with environment labels, recent history, live activity log, and API documentation link
- **Tested, packageable, and container-ready** with GitHub Actions CI

## Quick start

### Local development

```bash
uv sync --group dev
uv run uvicorn phantom_api.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Run quality gates:

```bash
uv run pytest -q
uv run python -m compileall -q phantom_api
```

### Docker

```bash
docker compose up --build
```

The compose volume preserves the local SQLite run history between container restarts.

## API workflow

List available, safe scenarios:

```bash
curl http://127.0.0.1:8000/api/scenarios
```

Generate a synthetic run after an explicit controlled-lab acknowledgement:

```bash
curl -X POST http://127.0.0.1:8000/api/runs \
  -H 'content-type: application/json' \
  -d '{
    "scenario_id":"process-discovery",
    "lab_authorized":true,
    "environment":"Portfolio Lab"
  }'
```

Read durable history and current report:

```bash
curl http://127.0.0.1:8000/api/runs
curl http://127.0.0.1:8000/api/reports/latest
```

Import an approved, pre-generated fixture export. This endpoint accepts the JSON provided in the request body only; it does not connect to or query a live tool:

```bash
curl -X POST http://127.0.0.1:8000/api/connectors/fixture-import \
  -H 'content-type: application/json' \
  -d '{
    "lab_authorized":true,
    "source":"approved-edr-export",
    "environment":"Authorized Lab",
    "observations":[{
      "technique_id":"T1057",
      "detection_triggered":false,
      "observed_at":"2026-08-31T12:00:00+00:00"
    }]
  }'
```

## API surface

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Interactive dashboard |
| `GET` | `/api/health` | Service readiness and operation mode |
| `GET` | `/api/scenarios` | Safe scenario catalog |
| `POST` | `/api/runs` | Create an authorized synthetic run |
| `POST` | `/api/connectors/fixture-import` | Ingest pre-generated approved fixture observations |
| `GET` | `/api/runs` | Persistent history, newest first |
| `GET` | `/api/runs/{run_id}` | One stored run |
| `GET` | `/api/reports/latest` | Aggregate coverage report |

## Architecture

```text
Browser dashboard
      │
      ▼
FastAPI application ───────► OpenAPI documentation
      │
      ├── Scenario catalog (versioned synthetic fixtures)
      ├── Authorization gate
      ├── Synthetic telemetry generator
      ├── Detection/coverage evaluator
      └── SQLite run repository
               │
               ▼
       Local durable portfolio data
```

See [docs/architecture.md](docs/architecture.md) for component boundaries and the extension roadmap.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `PHANTOM_DATABASE_PATH` | `data/phantom.sqlite3` | Local SQLite path for synthetic run records |

The database path is excluded from Git by default. No credentials or external security-platform configuration is accepted by this MVP.

## Safety and scope

PHANTOM is appropriate for authorized security education, defensive workflow design, reporting demonstrations, and synthetic-data test scenarios. It is intentionally **not** an attack framework or endpoint-control tool.

- Read [SECURITY.md](SECURITY.md) for the safety model and vulnerability reporting.
- Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing changes.
- The project is released under the [MIT License](LICENSE).

## Responsible-use notice

PHANTOM is provided for authorized defensive research, security education, and controlled validation workflows. The maintainer does not authorize misuse; each operator is responsible for obtaining permission and complying with applicable law, organizational policy, and provider terms. This notice does not grant permission to test systems or data you do not own or control.

## Roadmap

The next safe milestones are scenario packages with schema validation, richer detection-quality explanations, saved report exports, testable approved data adapters that consume **pre-generated** fixtures, user authentication, audit events, and deployment guides. Any future integration must preserve the non-executing default and require a reviewed adapter boundary.
