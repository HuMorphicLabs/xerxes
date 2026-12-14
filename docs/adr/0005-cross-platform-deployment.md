# ADR 0005: Cross-Platform Deployment Strategy

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Developers work on Windows 11 and Linux workstations, while the robot runs onboard a Raspberry Pi 5 (8 GB RAM, ARM64 Linux) with systemd and hardware buses (`I2C`, `SPI`, `UART/USB-Serial`, `GPIO`).

## Decision

- Manage Python environments with `uv` (`pyproject.toml` + `uv.lock`) and separate platform-specific dependencies into optional extras (`rpi` only installed on Linux/Pi).
- Manage Studio dependencies with `pnpm` (`pnpm-workspace.yaml` + `pnpm-lock.yaml`).
- Provide idempotent setup scripts for Windows (`tools/setup/bootstrap.ps1`), Linux (`tools/setup/bootstrap.sh`), and Raspberry Pi (`deployment/raspberry_pi/setup.sh`) alongside systemd unit templates (`deployment/raspberry_pi/systemd/`).
- Normalize line endings via `.gitattributes` and use `platformdirs` for cross-platform runtime/cache paths.

## Consequences

- Windows workstations never fail trying to build Linux-only `lgpio` or `evdev` wheels.
- Raspberry Pi deployment stays reproducible and integrates cleanly with `journald`.
