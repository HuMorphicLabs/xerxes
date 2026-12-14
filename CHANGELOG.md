# Changelog

All notable changes to the Xerxes project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-14

### Added
- Initialized modular cross-platform monorepo structure for Xerxes (22-DOF humanoid).
- Added configuration system (`config/*.yaml`, `config/profiles/*.yaml`) with strict separation between uncalibrated hardware limits and simulated/mock metadata.
- Implemented core backend runtime (`StateMachine`, `CommandBus`, `EventBus`, `Orchestrator`) starting in `DISARMED` state.
- Implemented HAL interfaces, capability reporting, backend registry, and `MockRobotBackend` producing clearly labeled synthetic telemetry for 22 joints.
- Implemented structured logging with `structlog` (UTC timestamps, correlation IDs, console/JSON formatting, rotating file output, live log streaming).
- Implemented FastAPI server with `/health`, `/api/v1/*`, and native WebSocket channels (`/ws/telemetry`, `/ws/events`, `/ws/logs`) with bounded queues, sequence numbers, heartbeats, and protocol versioning.
- Implemented `xerxes` CLI (`--version`, `doctor`, `devices`, `status`, `start`, `studio`, `config validate`, `logs`, and explicitly unavailable placeholders for hardware/motion commands).
- Created `design/ui/` design workspace with design tokens, wireframes, and full UI specifications for Xerxes Studio.
- Initialized `apps/studio/` React + TypeScript + Vite + Tailwind CSS production shell.
- Added cross-platform setup scripts, GitHub Actions CI workflows, ADRs (`0001`–`0007`), and `AGENTS.md`.
