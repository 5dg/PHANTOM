# Contributing to PHANTOM

PHANTOM welcomes contributions that improve safe, synthetic detection-validation workflows.

## Non-negotiable safety boundary

Contributions must not add live adversary execution, shell/PowerShell invocation, host inspection, credential access, persistence, scanning, lateral movement, endpoint control, network activity, or live third-party integrations. New scenario fixtures must remain deterministic synthetic telemetry records; connector work may only process analyst-supplied, pre-generated data.

## Development

```bash
uv sync --group dev
uv run pytest -q
uv run python -m compileall -q phantom_api
```

## Change process

1. Open an issue or explain the proposed change in a pull request.
2. Add a focused failing test before production code for each behavior.
3. Keep documentation and scenario safety statements current.
4. Run the full test and compilation gates before submitting.
5. Use clear conventional commit messages, such as `feat: add synthetic scenario metadata`.

## Scenario design checklist

Each scenario needs an ATT&CK technique identifier, clear label, category, synthetic events to detect, benign lookalikes to ignore, safety statement, and tests proving no host or network activity is represented as performed.
