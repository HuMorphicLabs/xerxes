# ADR 0003: REST and Native WebSocket Transport

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Both Xerxes Studio (React/TypeScript) and the `xerxes` CLI require low-latency, cross-platform communication with the backend runtime over HTTP and streaming channels, without Socket.IO protocol overhead or external brokers (Redis/MQTT/ROS 2).

## Decision

Use FastAPI with versioned REST endpoints under `/api/v1/` for system status, configuration, discovery, joint metadata, safety commands, and diagnostics, paired with native WebSocket channels:

- `/ws/telemetry` (20–30 Hz target, bounded outbound queue)
- `/ws/control` (exclusive control ownership, sequence numbers, stale-command rejection)
- `/ws/events` (state transitions, faults, safety events)
- `/ws/logs` (live structured log streaming)

Use JSON initially behind a `TransportSerializer` abstraction (`src/xerxes/transport/serialization/`) that allows switching telemetry frames to MessagePack binary encoding without altering application logic.

## Consequences

- Zero extra broker infrastructure required on Windows, Linux, or Raspberry Pi 5.
- Bounded queues and backpressure protect the runtime from slow UI clients.
- WebSocket is strictly non-deterministic monitoring/commanding; deterministic actuator loops stay inside the runtime/HAL or future C++/ESP32 layers.
