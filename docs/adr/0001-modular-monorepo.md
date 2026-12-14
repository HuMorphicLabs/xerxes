# ADR 0001: Modular Monorepo Architecture

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Xerxes spans Python robotics runtime, HAL drivers, FastAPI REST/WebSocket APIs, a Typer CLI, a React + TypeScript control station (`apps/studio`), future C++20 native kinematics/balance modules (`native/`), ESP32 firmware (`firmware/esp32/`), Webots simulation assets (`simulation/webots/`), and cross-platform deployment scripts.

## Decision

Organize Xerxes as a single modular monorepo managed with `uv` (Python) and `pnpm` workspaces (JavaScript/TypeScript), with strict module boundaries:

- `src/xerxes/` for backend runtime, HAL, drivers, safety, telemetry, API, and CLI.
- `apps/studio/` for the production Xerxes Studio web frontend.
- `design/ui/` for UI specifications, tokens, and wireframes separated from frontend code.
- `config/` for declarative YAML robot, joint, safety, and profile configurations.
- `native/`, `firmware/esp32/`, `protocols/`, `simulation/webots/`, `database/`, and `deployment/` for dedicated subsystems.

## Consequences

- Shared protocol schemas, configuration files, and CI pipelines stay versioned together.
- Frontend and backend changes can be validated in lockstep without cross-repo drift.
- Dependency isolation is maintained via optional Python dependency groups (`rpi`, `motion`, `vision`, `database`, `native`) so Windows developers are not forced to install Raspberry Pi or heavy ML packages.
