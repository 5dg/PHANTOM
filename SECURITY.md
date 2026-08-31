# Security Policy

## Safety model

PHANTOM is deliberately **synthetic-only**. It must not execute commands, inspect host state, collect credentials, enumerate services or processes, create network traffic, or connect to endpoint agents, SIEMs, EDRs, or cloud accounts.

Scenario runs generate deterministic, local records representing expected telemetry. This boundary is a product requirement, not a temporary implementation detail.

## Supported versions

The `main` branch and the latest tagged release receive fixes.

## Reporting a vulnerability

Please do not open public issues for suspected vulnerabilities. Contact the repository owner privately through GitHub's security-advisory reporting flow, or via the contact method listed on the owner's GitHub profile. Include reproduction steps, affected versions, and impact.

Do not include secrets, personal data, or production telemetry in reports.
