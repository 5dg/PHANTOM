# Architecture

## Design goal

PHANTOM demonstrates detection-validation product workflows without gaining access to a machine, a network, or a security platform. Every component must preserve that boundary.

## Components

```text
┌──────────────────────┐
│ Browser dashboard    │
│ - scenario selector  │
│ - report/history UI  │
└──────────┬───────────┘
           │ HTTP
┌──────────▼───────────┐
│ FastAPI application  │
│ - input validation   │
│ - authorization gate │
│ - OpenAPI docs       │
└──────┬─────────┬─────┘
       │         │
┌──────▼───┐ ┌───▼──────────────────┐
│ Catalog  │ │ Synthetic run service │
│ ATT&CK   │ │ deterministic payload │
└──────────┘ └──────────┬───────────┘
                        │
                 ┌──────▼──────┐
                 │ SQLite      │
                 │ local runs  │
                 └─────────────┘
```

## Safety invariants

1. Dashboard scenario runs emit structured synthetic metadata only.
2. The fixture connector accepts analyst-supplied, pre-generated observations; it does not retrieve, execute, or trigger activity.
3. `host_activity_performed` and `network_activity_performed` are always `false`.
4. The API requires `lab_authorized: true` before creating or importing an observation.
5. The application has no shell, subprocess, network-client, endpoint-agent, cloud, SIEM, or EDR integration.
6. SQLite records contain local project data only.

## Extension seams

Future contributors should add behavior behind explicit interfaces rather than coupling it to FastAPI routes:

- `catalog`: schema-validated scenario packages and ATT&CK metadata
- `evaluator`: deterministic coverage and detection-quality strategies
- `storage`: repository implementations for local test fixtures
- `reporting`: export formats that operate only on stored synthetic records
- `adapters`: reviewed, opt-in connectors that consume pre-generated data rather than trigger activity

A production expansion would add authentication, authorization policy, structured audit events, migrations, encrypted backups, scenario signing, and tenant isolation before connecting any external source.
