# Changelog

## Desktop hardware workflow

- Arm a selected set of verified motors and play only their motion tracks.

- Import the hand.py arm channels and Home pulses. Copy bounded arm tracks from Webots actions.

- Start offline, select a serial adapter in Calibration and test one channel while disarmed.
- Create a single-joint exercise, preview held angles and edit timing in Motion Studio.
- Use AI & Vision for local camera change detection and temporary scene classification.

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

## LSC desktop motion

- Added workbook angles, coupled neck mixing, LSC serial frames and Studio pose playback. See ADR 0008.

- Studio now supports local LSC calibration, individual pulse tests, relative-angle timelines, Webots pose previews, JSON exchange, IMU history and an operator guide.

- Allow one confirmed LSC bench pulse with provisional bounds and per-actuator calibration saves while whole-body motion stays disarmed.

- Overview now scans serial ports and switches between mock and LSC-24CH for the current session.

## Phase 2
Cognitive services, ODIN administration, CLI and dry-run coordination.

## Shared dashboard
Studio now opens the shared simulation dashboard and keeps the original operator routes under /operator. The dashboard build requires the sibling Simulation-Xerxes checkout.
Studio now serves dashboard and operator controls together on port 3201. The separate Vite desktop and preview servers have been retired.
