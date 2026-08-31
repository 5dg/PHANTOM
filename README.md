# PHANTOM

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Safety](https://img.shields.io/badge/mode-non--executing-55D59E)
![License](https://img.shields.io/badge/license-MIT-9D73FF)

**PHANTOM** is a backend-first detection-validation platform for purple-team workflows. It maps MITRE ATT&CK techniques to deterministic synthetic telemetry and approved, pre-generated fixture observations, stores local run history, and exposes coverage reporting through a documented API.

> **No live adversary activity.** PHANTOM never executes commands, inspects host state, enumerates processes or services, queries system information, creates network traffic, or connects to endpoint/security tools. Scenario runs are synthetic; the fixture connector accepts analyst-supplied JSON only and never retrieves or triggers telemetry itself.

## Capabilities

- Five MITRE ATT&CK-mapped scenario fixtures
- Explicit lab-authorization gate for every run or fixture import
- Durable local SQLite run history, configurable with `PHANTOM_DATABASE_PATH`
- Deterministic detection outcomes, coverage scoring, and risk-gap reports
- Pre-generated fixture-import connector for approved EDR/SIEM exports
- OpenAPI documentation and automated API tests
- Locked dependencies, wheel packaging, Docker configuration, and GitHub Actions CI

## Run locally

```bash
uv sync --group dev
uv run uvicorn phantom_api.main:app
```

The service is API-only. Use the OpenAPI route exposed by your deployment (`/docs`) or your preferred HTTP client.

Quality gates:

```bash
uv run pytest -q
uv run python -m compileall -q phantom_api
```

Docker:

```bash
docker compose up --build
```

## API workflow

Set `PHANTOM_URL` to the base URL for your running deployment, then list safe scenarios:

```bash
curl "$PHANTOM_URL/api/scenarios"
```

Create an explicitly authorized synthetic run:

```bash
curl -X POST "$PHANTOM_URL/api/runs" \
  -H 'content-type: application/json' \
  -d '{
    "scenario_id":"process-discovery",
    "lab_authorized":true,
    "environment":"Research Lab"
  }'
```

Read history and the latest report:

```bash
curl "$PHANTOM_URL/api/runs"
curl "$PHANTOM_URL/api/reports/latest"
```

Import an approved, pre-generated fixture export. PHANTOM processes only the JSON in this request; it does not connect to or query a live tool:

```bash
curl -X POST "$PHANTOM_URL/api/connectors/fixture-import" \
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
| `GET` | `/api/health` | Service readiness and operation mode |
| `GET` | `/api/scenarios` | Safe scenario catalog |
| `POST` | `/api/runs` | Create an authorized synthetic run |
| `POST` | `/api/connectors/fixture-import` | Ingest pre-generated approved fixture observations |
| `GET` | `/api/runs` | Persistent history, newest first |
| `GET` | `/api/runs/{run_id}` | One stored run |
| `GET` | `/api/reports/latest` | Aggregate coverage report |

## Architecture

```text
API client / OpenAPI consumer
          │
          ▼
FastAPI application
      │       │
      │       ├── Scenario catalog and authorization gate
      │       ├── Synthetic-run and fixture-import services
      │       ├── Detection/coverage evaluator
      │       └── SQLite repository
      ▼
Local durable validation data
```

See [docs/architecture.md](docs/architecture.md) for component boundaries and extension seams.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `PHANTOM_DATABASE_PATH` | `data/phantom.sqlite3` | Local SQLite path for run records |

No credentials or external security-platform configuration are accepted by this MVP.

## Safety and responsible use

PHANTOM is appropriate for authorized security education, defensive workflow design, reporting demonstrations, and synthetic-data validation. It is intentionally not an attack framework or endpoint-control tool.

The maintainer does not authorize misuse; each operator is responsible for obtaining permission and complying with applicable law, organizational policy, and provider terms. This project does not grant permission to test systems or data you do not own or control.

Read [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before extending the project. PHANTOM is released under the [MIT License](LICENSE).
