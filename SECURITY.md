# Security Policy

## Scope and Hardware Safety

Xerxes controls physical humanoid actuators (22-DOF servos), sensors, and network interfaces.
Security vulnerabilities in command arbitration, authentication, or transport layers can translate directly into unsafe physical motion.

## Rules

1. Never commit `.env` files, API keys, bearer tokens, TLS private keys, SSH keys, or personal recognition datasets.
2. Never bind control-plane services to `0.0.0.0` in production or remote profiles without authentication (`XERXES_CONTROL_TOKEN`) and network isolation.
3. Hardware execution requires explicit arming, valid calibration, and safety supervisor clearance. Never bypass command ownership or safety state checks.
4. Logs and telemetry streams must never emit authentication tokens, credentials, or personally identifiable data.

## Reporting a Vulnerability

Please report security issues privately to the HuMorphic Labs maintainers rather than opening a public GitHub issue. Include:

- Affected component or endpoint.
- Reproduction steps or proof of concept.
- Potential physical or software impact.
