# Architecture

## Design goal

PHANTOM demonstrates detection-validation product workflows without gaining access to a machine, a network, or a security platform. Every component must preserve that boundary.

## Components

```text
API client / OpenAPI consumer
          │ HTTP
┌─────────▼───────────┐
│ FastAPI application │  main.py
│ - input validation  │
│ - authorization gate│
│ - OpenAPI docs      │
└──┬───────────────┬──┘
   │ synthetic run │ fixture import
┌──▼───────────┐   │
│ Evaluator    │   │  evaluator.py
│ rules.py     │   │
│ catalog.py   │   │
└──┬───────────┘   │
   │               │
┌──▼───────────────▼──┐
│ SQLite repository   │  storage.py
└─────────┬───────────┘
          │ all records, newest first
┌─────────▼───────────┐
│ Report              │  reporting.py
└─────────────────────┘
```

| Module | Responsibility |
|---|---|
| `catalog.py` | Scenarios and their inert events, each marked `detect` or `ignore`. |
| `rules.py` | Rule format, limits, text matching and the baseline rules. |
| `evaluator.py` | Hits, misses, false positives, score, summary and suggested improvements. |
| `timestamps.py` | UTC conversion, sort keys and the future-date check. |
| `storage.py` | SQLite schema, upgrade, atomic writes and history reads. |
| `reporting.py` | Current result per technique, environment and kind of evidence. |
| `safety.py` | Catalog checks at startup. |

## Rule evaluation

`POST /api/runs` compares each event of the scenario with the caller's rules, or with the baseline rules when none are sent. Matching uses only case-insensitive equality, substring, prefix and suffix checks. Rule and value counts are limited, so the work per request is bounded. The formula is in the [README](../README.md#scoring). The evaluation is stored with the run, and the report never evaluates rules again.

## Storage

- One table, `synthetic_runs`, holds synthetic and imported records as JSON. `completed_at_utc` is a fixed-width UTC timestamp used for ordering; ties are ordered by insertion, newest first.
- The database is opened when the server starts, or on first use when the application runs without startup events. Importing `phantom_api.main` touches no files.
- Databases without `completed_at_utc` get the column and its values in one transaction. The original `completed_at` and `payload` values are not changed.
- Every write is one `BEGIN IMMEDIATE` transaction, so an import is stored completely or not at all. Each operation uses its own connection and closes it. Concurrent writers wait up to 30 seconds for the lock.

## Report

The report reads all records in one pass and keeps only the current results in memory. Results are grouped by kind of evidence, environment and technique. Imported observations of one technique from the same import, up to 24 hours before the newest one, form one result. Future-dated records and fixed scores from earlier versions are counted but never used as current results.

## Safety invariants

1. Scenario runs compare rules with inert built-in events only.
2. The fixture connector accepts analyst-supplied, pre-generated observations; it does not retrieve, execute, or trigger activity.
3. `host_activity_performed` and `network_activity_performed` are always `false`.
4. The API requires `lab_authorized: true` before creating or importing an observation.
5. The application has no shell, subprocess, code-evaluation, network-client, endpoint-agent, cloud, SIEM, or EDR integration.
6. SQLite records contain local project data only.

## Extension seams

Future contributors should add behavior behind explicit interfaces rather than coupling it to FastAPI routes:

- `catalog`: more scenarios, events and ATT&CK metadata
- `rules`: more event fields or bounded operators
- `storage`: repository implementations for local test fixtures
- `reporting`: export formats that operate only on stored records
- `adapters`: reviewed, opt-in connectors that consume pre-generated data rather than trigger activity

A production expansion would add authentication, authorization policy, structured audit events, versioned migrations, encrypted backups, scenario signing, and tenant isolation before connecting any external source.
