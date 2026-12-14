# ADR 0006: Safety State Machine and Command Ownership

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

A 22-DOF humanoid robot driven by PWM servos without position feedback in its baseline configuration poses mechanical and personal safety risks if multiple clients send conflicting commands, if devices move automatically upon connection, or if uncalibrated limits are assumed.

## Decision

Implement a centralized safety supervisor and explicit state machine (`OFFLINE`, `CONNECTED`, `DISARMED`, `ARMED`, `EXECUTING`, `STOPPING`, `FAULT`) in `src/xerxes/safety/` and `src/xerxes/runtime/`:

- Runtime always initializes in `DISARMED`.
- Connecting hardware or opening the UI never moves servos or auto-arms.
- A centralized `CommandBus` enforces single active control ownership and stale-command rejection.
- Distinct stop primitives are modeled: `software_stop`, `controlled_stop`, `actuator_power_isolation`, and `physical_emergency_stop`.
- Hardware profiles block actuator output when `calibrated` is `false`.

## Consequences

- Predictable, auditable transitions before any physical torque can be applied.
- Clear UX and CLI feedback when commands are rejected due to safety state or missing calibration.
