# PHANTOM

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Mode](https://img.shields.io/badge/mode-non--executing-55D59E)
![License](https://img.shields.io/badge/license-MIT-9D73FF)

## What PHANTOM is for

**PHANTOM is a backend-first detection-validation service for purple-team and detection-engineering workflows.** You describe your detection rules in a small JSON format. PHANTOM compares them with built-in synthetic events for a MITRE ATT&CK technique and reports what they catch, what they miss and which benign events they wrongly flag. It can also store results you exported from your own tools and report on both kinds of evidence, kept apart.

The project is designed for a common defensive question:

> *If a technique is observed in our environment, do our detection workflows produce useful visibility and an analyst-ready result?*

PHANTOM helps with that question in two ways:

- **Synthetic runs** test rule logic. Every scenario holds events that should be detected and benign lookalikes that should not.
- **Fixture imports** record what your own tools did or did not detect.

> **Passing synthetic events does not prove production coverage.** A synthetic score of 100 means the rules you sent matched PHANTOM's few built-in events. It says nothing about whether your real telemetry is collected, whether your SIEM runs the same logic, or whether other variants of the technique are caught. Imported results are closer to production, but PHANTOM repeats what the caller states and cannot verify it.

> **Strict boundary:** PHANTOM never runs commands, invokes PowerShell, scans a host, enumerates services or processes, creates network traffic, or connects to an endpoint agent, EDR, SIEM, cloud tenant, or threat-intelligence service. It only compares text: rules and results sent by an authorized caller, and events from its own catalog.

---

## Core use cases

### 1. Rule validation on synthetic events

An engineer sends detection rules with a scenario ID and gets a stable result structure for reports, CI checks or downstream test suites.

For example, the `process-discovery` scenario covers ATT&CK **T1057 — Process Discovery** with four events to detect and three benign lookalikes. The result lists hits, misses, false positives, a score and suggested improvements. Without rules in the request, PHANTOM evaluates its built-in baseline rules. No host process enumeration occurs.

### 2. Approved telemetry-export analysis

Organizations often have exported or pre-generated JSON from an EDR, SIEM, or lab environment. The fixture-import connector accepts that caller-provided data for any technique ID in ATT&CK format and reports it separately from synthetic results.

The connector is intentionally **inbound only**: it does not authenticate to third-party services, fetch remote data, or trigger collection.

### 3. Coverage and gap reporting

`GET /api/reports/latest` reads every stored record and shows the current state of each technique in each environment:

- status, score, missed events, false positives and suggested improvements;
- separate `synthetic` and `imported` sections, each with its own coverage;
- the lowest-scoring current result as the highest risk gap;
- totals over the full history (`runs_completed`, `detections_triggered`); and
- a clear statement of whether the report includes synthetic or pre-generated fixture data.

### 4. API engineering example

The project demonstrates typed FastAPI contracts, input validation, SQLite persistence, deterministic rule evaluation, isolated tests, package builds, Docker configuration, dependency locking, CI, and documented safety constraints.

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

The built-in catalog is small and deterministic so its behavior is easy to test and explain. The last column is the computed score of the built-in baseline rules, which are simple on purpose: each one misses events or flags benign ones.

| Scenario | Scenario ID | ATT&CK technique | Category | Baseline hits | Baseline false positives | Baseline score |
|---|---|---|---|---:|---:|---:|
| Process Discovery Visibility | `process-discovery` | `T1057` | Discovery | 3 of 4 | 0 of 3 | 75 |
| PowerShell Observation | `powershell-observation` | `T1059.001` | Execution | 3 of 4 | 1 of 3 | 50 |
| System Information Discovery Visibility | `system-information-discovery` | `T1082` | Discovery | 4 of 4 | 1 of 3 | 67 |
| Network Configuration Visibility | `network-configuration-observation` | `T1016` | Discovery | 3 of 5 | 0 of 3 | 60 |
| Service Discovery Visibility | `service-discovery-observation` | `T1007` | Discovery | 2 of 4 | 1 of 3 | 33 |

`GET /api/scenarios` returns every scenario with its events. `GET /api/rules/baseline` returns the baseline rules in the format described below.

Each catalog item is machine-validated at application startup. A scenario is rejected unless it is explicitly marked safe, uses the `synthetic_telemetry` execution mode, and holds both events to detect and benign events.

---

## Detection rules

```json
{
  "id": "process-listing",
  "title": "Process listing by a user",
  "technique_id": "T1057",
  "match": {
    "any": [
      {"field": "process.name", "op": "equals", "values": ["tasklist.exe", "ps"]},
      {"field": "process.command_line", "op": "contains", "values": ["get-process"]}
    ],
    "none": [
      {"field": "process.parent.name", "op": "equals", "values": ["monitoring-agent.exe"]}
    ]
  }
}
```

- A rule matches an event when every condition in `all` matches, at least one in `any` matches (if `any` is present), and none in `none` matches. `all` or `any` must hold at least one condition.
- A condition matches when any of its `values` matches. Text comparison ignores case. A field that the event does not have never matches.
- Fields: `event.category`, `host.os`, `process.name`, `process.command_line`, `process.parent.name`, `script.text`, `user.name`.
- Operators: `equals`, `contains`, `starts_with`, `ends_with`. There are no regular expressions, wildcards, counts or event sequences, and rules are never executed as code.
- A rule applies to its own `technique_id` and to that technique's sub-techniques. Other rules in the request are listed in `ignored_rules`, so the same rule set can be sent for every scenario.
- Limits: 20 rules per request, 10 conditions per group, 20 values per condition, 200 characters per value and 500 values in total. Unknown keys, fields or operators, duplicate rule IDs and an empty rule list are rejected with `422`.

Rules belong to one request and are not stored. The run keeps the IDs of the evaluated rules and a SHA-256 digest of their content, so you can tell which results came from the same rules.

PHANTOM does not read Sigma, KQL, SPL or other rule languages. You translate the logic you want to test.

---

## Scoring

**Synthetic runs**

```text
score = 100 × (detected events ÷ events to detect) × (benign events without an alert ÷ benign events)
```

The result is rounded to the nearest whole number. A rule that matches nothing scores 0, and so does a rule that matches everything. The baseline for `T1059.001` detects 3 of 4 events and flags 1 of 3 benign ones: 100 × 3/4 × 2/3 = 50.

`detection.triggered` is `true` when at least one event to detect was matched. `detection.status` is one of:

| Status | Meaning |
|---|---|
| `detected` | All events were detected, with no false positives. |
| `noisy` | All events were detected, but benign events were flagged too. |
| `partial` | Some events were missed. |
| `missed` | No event was detected. |

**Imports**

Each observation scores 100 when it was detected and 0 when it was not. In the report, a technique scores the share of its current observations that were detected. Imports carry no false-positive data, so the report shows `false_positives: null` for them.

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
        Rule evaluation or observed outcome
                     │
                     ▼
           SQLite validation repository
                     │
                     ▼
   Run history, technique metrics, and gap report
```

### Synthetic scenario runs

`POST /api/runs` accepts a known `scenario_id`, an environment label, `lab_authorized: true` and optional `rules`. PHANTOM creates a completed record with:

- `execution_mode: "synthetic_telemetry"`;
- `telemetry.synthetic: true`;
- `host_activity_performed: false`;
- `network_activity_performed: false`; and
- the computed detection outcome, score and `evaluation` with hits, misses, false positives, a summary and suggested improvements.

### Fixture imports

`POST /api/connectors/fixture-import` accepts an authorized source label plus 1 to 100 pre-generated observations. Each observation contains a technique ID, detection outcome, and timestamp. PHANTOM stores it as `execution_mode: "imported_fixture"`. An import is stored completely or not at all.

Technique IDs must look like `T1110` or `T1110.003`. PHANTOM checks the format only. It ships names for its five catalog techniques and no full ATT&CK list, so other techniques have `technique_name: null` and `technique_in_catalog: false`.

Imported records are not synthetic, but PHANTOM still guarantees it performed no host or network activity.

### Timestamps

- Times are stored, compared and returned in UTC. `telemetry.observed_at_supplied` keeps the time as it was sent. Records from earlier versions keep their original time text in the history but are sorted and reported in UTC.
- A time without an offset is read as UTC, and the import response contains a warning.
- An observation dated more than five minutes in the future is stored and appears in the history, with a warning. It does not count as a current result until that time has come.

### What counts as the current result

The report keeps one current result per technique and environment, separately for synthetic and imported evidence:

- **Synthetic:** the newest run.
- **Imported:** the observation with the newest observation time, not the newest upload. If its import holds more observations of the same technique from the 24 hours before it, they are judged together as one exercise, so one detected event cannot hide a missed one. If two imports have the same newest time, the later upload counts.

Older records stay in `GET /api/runs` and in `records_in_history`, but no longer affect coverage or the risk gap. `coverage` at the top level is the mean of all current results from both sections. Use the coverage inside `synthetic` and `imported` when you need to keep them apart. `highest_risk_gap` is `null` when nothing was tested or every current result scores 100.

---

## API reference

The OpenAPI interface is exposed by the service at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Returns operational status and the service’s synthetic-only mode. |
| `GET` | `/api/scenarios` | Lists the safe, built-in ATT&CK scenario catalog with its events. |
| `GET` | `/api/rules/baseline` | Returns the built-in baseline rules. |
| `POST` | `/api/runs` | Evaluates rules against one scenario and stores the result. |
| `POST` | `/api/connectors/fixture-import` | Stores approved pre-generated observations without contacting a live tool. |
| `GET` | `/api/runs` | Returns stored validation records, newest first. `limit` is 1 to 200 (default 100); `offset` skips records. |
| `GET` | `/api/runs/{run_id}` | Returns one stored record. |
| `GET` | `/api/reports/latest` | Returns current results per technique, coverage, priority gap, and safety context. |

### Example workflow

Set `PHANTOM_URL` to the base URL of the deployment you are using, for example `http://127.0.0.1:8000`.

```bash
curl "$PHANTOM_URL/api/scenarios"
```

Evaluate the baseline rules against a scenario:

```bash
curl -X POST "$PHANTOM_URL/api/runs" \
  -H 'content-type: application/json' \
  -d '{
    "scenario_id":"process-discovery",
    "lab_authorized":true,
    "environment":"Research Lab"
  }'
```

Evaluate your own rule against the same scenario:

```bash
curl -X POST "$PHANTOM_URL/api/runs" \
  -H 'content-type: application/json' \
  -d '{
    "scenario_id":"process-discovery",
    "lab_authorized":true,
    "environment":"Research Lab",
    "rules":[{
      "id":"process-listing",
      "technique_id":"T1057",
      "match":{
        "any":[
          {"field":"process.name","op":"equals","values":["tasklist.exe","ps"]},
          {"field":"process.command_line","op":"contains","values":["get-process"]}
        ],
        "none":[
          {"field":"process.parent.name","op":"equals","values":["monitoring-agent.exe"]}
        ]
      }
    }]
  }'
```

This rule still misses the `wmic` event, so it scores 75 with the status `partial`.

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

PHANTOM uses a local SQLite database. The file is created when the server starts, not when the package is imported.

| Variable | Default | Meaning |
|---|---|---|
| `PHANTOM_DATABASE_PATH` | `data/phantom.sqlite3` in the working directory | Filesystem path for local run history. |

Databases from earlier versions are upgraded when they are opened. Earlier versions gave every synthetic run a fixed score without evaluating anything. Those runs stay in the history with `scoring: "legacy_fixed_score"`, but the report leaves them out of coverage and counts them in `legacy_fixed_score_records`. Earlier imports are scored again from their recorded outcome, each on its own.

The SQLite files in `data/` are ignored by Git. The service does not accept security-platform credentials or external connector configuration.

---

## Run and verify

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/). The server listens on `http://127.0.0.1:8000`.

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
