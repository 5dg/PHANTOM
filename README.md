# PHANTOM

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Mode](https://img.shields.io/badge/mode-non--executing-55D59E)
![License](https://img.shields.io/badge/license-MIT-9D73FF)

## What PHANTOM is for

**PHANTOM is a backend-first detection-validation service for purple-team and detection-engineering workflows.** It gives defenders a controlled way to record a MITRE ATT&CK technique, model the visibility they expect to receive, score that coverage, and identify the weakest tested area.

The project is designed for a common defensive question:

> *If a technique is observed in our environment, do our detection workflows produce useful visibility and an analyst-ready result?*

PHANTOM answers that question with deterministic scenario fixtures and approved, pre-generated observation imports. It is deliberately useful for API integration tests, reporting pipelines, training exercises, and detection-content demonstrations without becoming an endpoint-control or attack-execution tool.

> **Strict boundary:** PHANTOM never runs commands, invokes PowerShell, scans a host, enumerates services or processes, creates network traffic, or connects to an endpoint agent, EDR, SIEM, cloud tenant, or threat-intelligence service. It models observations supplied by its scenario catalog or by an authorized caller.

---

## Core use cases

### 1. Detection-validation fixtures

An engineer can create a known-safe run for a technique and obtain a stable result structure for use in reports, CI checks, or downstream test suites.

For example, a `process-discovery` scenario represents the defensive visibility expected for ATT&CK **T1057 — Process Discovery**. PHANTOM returns a completed run, synthetic telemetry metadata, an expected detection result, and a coverage score. No host process enumeration occurs.

### 2. Approved telemetry-export analysis

Organizations often have exported or pre-generated JSON from an EDR, SIEM, or lab environment. The fixture-import connector accepts that caller-provided data, maps the declared technique IDs to PHANTOM’s catalog, and incorporates the results into coverage reporting.

The connector is intentionally **inbound only**: it does not authenticate to third-party services, fetch remote data, or trigger collection.

### 3. Coverage and gap reporting

PHANTOM aggregates stored runs into an API report containing:

- number of unique ATT&CK techniques tested;
- number of completed validation records;
- number of expected detections triggered;
- average coverage score;
- the lowest-scoring technique, reported as the current risk gap; and
- a clear statement of whether the report includes synthetic or pre-generated fixture data.

### 4. Portfolio-grade API engineering

The project demonstrates typed FastAPI contracts, input validation, SQLite persistence, deterministic service logic, isolated tests, package builds, Docker configuration, dependency locking, CI, and documented safety constraints.

---

## What PHANTOM does **not** do

PHANTOM is not:

- an attack framework;
- a red-team agent;
- an endpoint-management system;
- an EDR or SIEM replacement;
- a network scanner or credential-access tool;
- a live connector for external security platforms; or
- an automated remediation product.

The application records validation evidence. It does not generate or execute adversary activity.

---

## Scenario catalog

The built-in catalog is intentionally small and deterministic so its behavior is easy to test and explain.

| Scenario | ATT&CK technique | Category | Deterministic baseline coverage |
|---|---|---:|---:|
| Process Discovery Visibility | `T1057` | Discovery | 92% |
| PowerShell Observation | `T1059.001` | Execution | 68% |
| System Information Discovery Visibility | `T1082` | Discovery | 84% |
| Network Configuration Visibility | `T1016` | Discovery | 76% |
| Service Discovery Visibility | `T1007` | Discovery | 55% |

Each catalog item is machine-validated at application startup. A scenario is rejected unless it is explicitly marked safe and uses the `synthetic_telemetry` execution mode.

---

## Data flow

```text
API client / CI job / analyst tool
              │
              ▼
      FastAPI validation layer
              │
      ┌───────┴───────────────────────────┐
      │                                   │
      ▼                                   ▼
Synthetic scenario run          Approved fixture import
      │                                   │
      └──────────────┬────────────────────┘
                     ▼
        Deterministic coverage evaluator
                     │
                     ▼
           SQLite validation repository
                     │
                     ▼
   Run history, technique metrics, and gap report
```

### Synthetic scenario runs

`POST /api/runs` accepts a known `scenario_id`, an environment label, and `lab_authorized: true`. PHANTOM creates a completed record with:

- `execution_mode: "synthetic_telemetry"`;
- `telemetry.synthetic: true`;
- `host_activity_performed: false`;
- `network_activity_performed: false`; and
- a deterministic detection outcome and coverage score from the catalog.

### Fixture imports

`POST /api/connectors/fixture-import` accepts an authorized source label plus pre-generated observations. Each observation contains a technique ID, detection outcome, and timestamp. PHANTOM stores it as `execution_mode: "imported_fixture"`.

Imported records are not synthetic, but PHANTOM still guarantees it performed no host or network activity. A detection marked `false` produces a coverage score of `0`; a detection marked `true` uses the corresponding catalog baseline.

---

## API reference

The OpenAPI interface is exposed by the service at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Returns operational status and the service’s synthetic-only mode. |
| `GET` | `/api/scenarios` | Lists the safe, built-in ATT&CK scenario catalog. |
| `POST` | `/api/runs` | Creates one explicit, authorized synthetic validation record. |
| `POST` | `/api/connectors/fixture-import` | Stores approved pre-generated observations without contacting a live tool. |
| `GET` | `/api/runs` | Returns stored validation records, newest first. |
| `GET` | `/api/runs/{run_id}` | Returns one stored record. |
| `GET` | `/api/reports/latest` | Returns coverage metrics, priority gap, and safety context. |

### Example workflow

Set `PHANTOM_URL` to the base URL of the deployment you are using.

```bash
curl "$PHANTOM_URL/api/scenarios"
```

Create a safe validation record:

```bash
curl -X POST "$PHANTOM_URL/api/runs" \
  -H 'content-type: application/json' \
  -d '{
    "scenario_id":"process-discovery",
    "lab_authorized":true,
    "environment":"Research Lab"
  }'
```

Read the history and coverage report:

```bash
curl "$PHANTOM_URL/api/runs"
curl "$PHANTOM_URL/api/reports/latest"
```

Import an approved pre-generated observation:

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

---

## Storage and configuration

PHANTOM uses a local SQLite repository. It is intentionally simple enough for a self-contained portfolio project while still demonstrating durable data handling.

| Variable | Default | Meaning |
|---|---|---|
| `PHANTOM_DATABASE_PATH` | `data/phantom.sqlite3` | Filesystem path for local run history. |

SQLite files are ignored by Git. The service does not accept security-platform credentials or external connector configuration.

---

## Run and verify

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
uv run uvicorn phantom_api.main:app
```

Run the quality gates:

```bash
uv run pytest -q
uv run python -m compileall -q phantom_api
uv build
```

Docker configuration is included for containerized API deployment:

```bash
docker compose up --build
```

---

## Production evolution

PHANTOM intentionally stops short of enterprise claims. A production deployment would need authentication, role-based authorization, audited approvals, database migrations, multi-environment tenancy, retention controls, signing for scenario packages, encryption/backups, observability, and carefully reviewed read-only data adapters.

Those additions should preserve PHANTOM’s core rule: **the service may analyze stored or caller-provided validation evidence, but it must not execute activity on a target system.**

---

## Safety and responsible use

PHANTOM is for authorized defensive engineering, education, controlled research labs, and validation of detection/reporting workflows.

The maintainer does not authorize misuse. Every operator is responsible for obtaining permission and complying with applicable law, organizational policy, and provider terms. This project does not grant permission to test systems, data, or accounts you do not own or control.

Read [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [docs/architecture.md](docs/architecture.md) before extending the project. PHANTOM is released under the [MIT License](LICENSE).
