# AGENTS.md — Persistent Guidelines for Coding Agents

This file defines mandatory architectural, safety, and workflow rules for AI coding agents working in the Xerxes repository.

## 1. Repository & Safety Invariants

1. **Single Hardware Ownership**: Physical hardware (LSC-24CH serial port, IMU I2C/SPI, GPIO, ESP32 link) must be owned exclusively by the backend runtime via `src/xerxes/hal/`. Never access serial/I2C/GPIO directly from the CLI, FastAPI route handlers, or frontend.
2. **Always Initialize Disarmed**: The robot runtime must always boot into `DISARMED` (or `OFFLINE` -> `CONNECTED` -> `DISARMED`). Never auto-arm or transmit servo commands on connection.
3. **Never Fabricate Calibration or Hardware Values**: Do not invent servo channel IDs, pulse widths, joint directions, or mechanical limits when real calibration is absent. Leave unverified hardware fields explicitly `null` / `uncalibrated` and mark synthetic telemetry as `simulated: true`.
4. **Preserve Existing Simulation Files**: Do not overwrite, relocate, or modify existing Webots worlds, PROTOs, meshes, or motions under `simulation/webots/` without verifying dependencies.
5. **Honest Unimplemented Commands**: Unimplemented CLI commands or API endpoints must explicitly report unavailability (`NotImplementedError` / HTTP `501` / CLI exit non-zero) rather than faking physical execution.
6. **Feedback Honesty**: Distinguish `commanded_deg`, `measured_deg` (physical sensor), `estimated_deg` (model/sim estimate), and `feedback_available: false`. Never represent simulated or commanded angles as measured hardware feedback.

## 2. Architecture Boundaries

- `src/xerxes/hal/`: Hardware abstraction interfaces, capability flags, backend registry, and backend implementations (`mock`, `webots`, `lsc24`, `esp32`).
- `src/xerxes/runtime/`: `Orchestrator`, `StateMachine`, `CommandBus`, `EventBus`.
- `src/xerxes/safety/`: Safety supervisor, state transitions, stop modes (software stop, controlled stop, actuator power isolation, E-stop).
- `src/xerxes/api/` & `src/xerxes/transport/`: FastAPI REST (`/api/v1/`) and native WebSocket (`/ws/telemetry`, `/ws/control`, `/ws/events`, `/ws/logs`).
- `src/xerxes/cli/`: Typer + Rich CLI talking to the backend runtime (local or remote), never touching hardware directly.
- `apps/studio/`: React + TypeScript + Vite Xerxes Studio frontend.
- `design/ui/`: UI/UX specifications, wireframes, and design tokens (kept separate from `apps/studio/`).

## 3. Coding & Verification Standards

- Use `uv` for Python (`uv sync`, `uv run pytest`, `uv run ruff check .`, `uv run mypy`).
- Use `pnpm` for JavaScript/TypeScript (`pnpm install`, `pnpm --filter xerxes-studio ...`).
- Keep WebSocket/UI/AI/DB loops decoupled from deterministic motion control loops.
- Use bounded queues and non-blocking logging so telemetry or disk I/O never stalls motion control.
- Never commit `.env`, credentials, private calibration backups, recognition datasets, or generated `runtime/` logs.
- Update `CHANGELOG.md` and `docs/adr/` when making significant architectural changes.
