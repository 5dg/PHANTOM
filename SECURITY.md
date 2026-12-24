# Security Policy

## Safety model

PHANTOM is deliberately **non-executing**. Scenario runs compare caller-supplied rules with built-in synthetic events, without executing them or accepting regular expressions; the fixture connector accepts analyst-supplied, pre-generated observations only. PHANTOM must not execute commands, inspect host state, collect credentials, enumerate services or processes, create network traffic, or connect to endpoint agents, SIEMs, EDRs, or cloud accounts.

This boundary is a product requirement, not a temporary implementation detail.

## Supported versions

The `main` branch and the latest tagged release receive fixes.

## Reporting a vulnerability

Please do not open public issues for suspected vulnerabilities. Contact the repository owner privately through GitHub's security-advisory reporting flow, or via the contact method listed on the owner's GitHub profile. Include reproduction steps, affected versions, and impact.

Do not include secrets, personal data, or production telemetry in reports.
