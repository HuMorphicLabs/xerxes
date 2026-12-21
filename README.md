# Xerxes â€” 22-DOF Humanoid Robot Software Platform

Xerxes is a modular, cross-platform robotics control, simulation, telemetry, and operator station monorepo for a 22-DOF humanoid robot.

## Hardware Specifications (Target Platform)

- **Degrees of Freedom (22 DOF total)**:
  - **Legs:** 6 DOF per leg (12 DOF: hip yaw/roll/pitch, knee pitch, ankle pitch/roll)
  - **Arms:** 3 DOF per arm (6 DOF: shoulder pitch/roll, elbow pitch)
  - **Waist:** 1 DOF (`waist_yaw`)
  - **Neck:** 3 DOF (`neck_yaw`, `neck_pitch`, `neck_roll`)
- **Servo Controller:** Hiwonder LSC-24CH PWM servo controller (physical driver disabled in Phase 1)
- **Onboard Compute:** Raspberry Pi 5 (8 GB RAM)
- **IMU:** ICM-20948 9-axis IMU (reserved)
- **Future Extensions:** ESP32 real-time controller (`firmware/esp32/`), external position feedback across 22 joints, C++20 native kinematics/balance (`native/`).

## Software Architecture

- **Hardware Abstraction Layer (`src/xerxes/hal/`)**: Dependency-inverted interfaces (`RobotBackend`, `ActuatorBackend`, `ImuBackend`), explicit `BackendCapabilities`, and `BackendRegistry`.
- **Centralized Runtime (`src/xerxes/runtime/`)**: Single-owner `RuntimeOrchestrator`, `SafetySupervisor` state machine (`OFFLINE`, `CONNECTED`, `DISARMED`, `ARMED`, `EXECUTING`, `STOPPING`, `FAULT`), `CommandBus` (exclusive control ownership & stale-command rejection), and `EventBus`.
- **REST & Native WebSocket API (`src/xerxes/api/`, `src/xerxes/transport/`)**: FastAPI `/api/v1/` endpoints and native WebSocket channels (`/ws/telemetry`, `/ws/control`, `/ws/events`, `/ws/logs`) with JSON default and MessagePack codec abstraction.
- **CLI (`src/xerxes/cli/`)**: Cross-platform `xerxes` Typer + Rich CLI talking to the backend runtime without direct hardware access.
- **Xerxes Studio (`apps/studio/`)**: Dark-first React + TypeScript + Vite industrial control station backed by design specifications and tokens in `design/ui/`.

## Repository Structure

```text
xerxes/
â”œâ”€â”€ apps/studio/          # Xerxes Studio React + TypeScript frontend shell
â”œâ”€â”€ config/               # Robot, 22-DOF joint topology, safety, network, and profile YAML
â”œâ”€â”€ design/ui/            # Design system specs, wireframes, and JSON tokens
â”œâ”€â”€ deployment/           # Windows, Linux, and Raspberry Pi systemd deployment
â”œâ”€â”€ docs/adr/             # Architecture Decision Records (0001-0007)
â”œâ”€â”€ firmware/esp32/       # Reserved ESP-IDF FreeRTOS controller skeleton
â”œâ”€â”€ native/               # Reserved C++20 Eigen/Pinocchio/Ruckig CMake skeleton
â”œâ”€â”€ protocols/            # Versioned protocol JSON schemas
â”œâ”€â”€ runtime/              # Gitignored runtime logs, recordings, telemetry, cache
â”œâ”€â”€ simulation/webots/    # Reserved Webots world, PROTO, mesh, and motion workspace
â”œâ”€â”€ src/xerxes/           # Python backend runtime, HAL, API, transport, safety, CLI
â”œâ”€â”€ tests/                # Unit, integration, and protocol tests
â””â”€â”€ tools/setup/          # Cross-platform bootstrap scripts
```

## Software Stack

- **Backend & CLI:** Python 3.12+, FastAPI, Uvicorn, Pydantic v2, PySerial, NumPy, PyYAML, MessagePack, Structlog, Psutil, Typer, Rich, HTTPX, Websockets
- **Frontend (`xerxes-studio`):** React 18, TypeScript (strict), Vite, Tailwind CSS, Zustand, TanStack Query, React Router, Lucide React, Zod, MessagePack
- **Quality & Tooling:** `uv`, `pnpm`, Ruff, mypy (strict), Pytest, ESLint, Prettier, Vitest, pre-commit, GitHub Actions

## Installation

### Windows / Linux

Ensure `uv` (`>=0.5`), `Node.js` (`>=20`), and `pnpm` (`>=9`) are installed, then run:

```powershell
# Windows
.\tools\setup\bootstrap.ps1
```

```bash
# Linux
bash tools/setup/bootstrap.sh
```

Or manually:

```bash
uv sync
pnpm install
```

### Raspberry Pi 5 (ARM64 Linux)

```bash
bash deployment/raspberry_pi/setup.sh
```

## Running Backend & Studio

1. **Validate configuration & inspect environment:**
   ```bash
   uv run xerxes doctor
   uv run xerxes config validate
   ```
2. **Start the desktop runtime offline, then choose your adapter in Calibration**
   ```bash
   uv run xerxes start --profile desktop
   ```
3. **Start Xerxes Studio in another terminal:**
   ```bash
   pnpm --filter xerxes-studio dev
   ```
   Open `http://127.0.0.1:3201`.
4. **Build Xerxes Studio for production:**
   ```bash
   pnpm --filter xerxes-studio build
   ```

## Operating Profiles

| Profile | Description | Phase 1 Status |
| --- | --- | --- |
| `mock` | Synthetic 22-DOF telemetry without hardware | Active |
| `webots` | Webots physics simulation bridge | Reserved (Phase 2) |
| `desktop` | Direct PC-to-LSC-24CH bench control | Individual disarmed tests, verified calibration required for playback |
| `raspberry_pi` | Onboard Raspberry Pi 5 control | Disabled until calibrated |
| `remote` | Client CLI/Studio targeting remote runtime | Supported for status/logs |
| `esp32` | Real-time ESP32 bridge | Reserved (Future) |

## Safety Limitations (Phase 1)

- Runtime always initializes in `DISARMED`.
- Physical servo transmission is **disabled**; no servo IDs, pulse widths, joint directions, or mechanical limits are assumed in `config/joints.yaml` or `config/calibration.yaml`.
- All mock telemetry is explicitly flagged `simulated: true` with `measured_deg: null` and `feedback_available: false`.
- Reserved CLI commands (`xerxes arm`, `xerxes calibrate`, `xerxes motion`, etc.) explicitly report unavailability and never fake physical execution.

## Development Verification

```bash
uv run ruff check .
uv run mypy
uv run pytest
pnpm --filter xerxes-studio lint
pnpm --filter xerxes-studio typecheck
pnpm --filter xerxes-studio test
pnpm --filter xerxes-studio build
```

[Hybrid neck calibration](docs/neck.md)

## Cognitive systems

[ODIN team setup and legacy import](setup.md)

[Setup, service ownership, ODIN migration and command reference](docs/cognition/README.md)
