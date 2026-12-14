# ADR 0002: Hardware Abstraction Layer (HAL)

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Xerxes must support development without hardware (`mock`), physics simulation (`webots`), direct desktop bench testing (`desktop`), onboard Raspberry Pi 5 execution (`raspberry_pi`), remote operator connections (`remote`), and future ESP32 real-time control (`esp32`). Motion planning and UI/CLI control must remain independent of the underlying actuator transport.

## Decision

Define typed HAL interfaces (`ActuatorBackend`, `ImuBackend`, `RobotBackend`) and explicit `BackendCapabilities` under `src/xerxes/hal/`. Backends register with a central `BackendRegistry` and report honest capability flags (`supports_position_feedback`, `simulated`, `hardware_connected`, `supported_stop_modes`).

## Consequences

- Higher-level runtime and motion services depend only on HAL interfaces (dependency inversion).
- Physical hardware resources have single ownership inside the active backend managed by the runtime orchestrator.
- Simulated/mock backends are always flagged `simulated=True` and never masquerade as measured physical feedback.
