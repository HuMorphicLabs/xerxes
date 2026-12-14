# ADR 0004: Python and C++ Hybrid Motion Stack

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Python 3.12+ provides rapid iteration for orchestration, FastAPI APIs, CLI tooling, and Webots/HAL integration, while future 100–200 Hz whole-body kinematics, dynamics, Ruckig trajectory generation, and balance control require deterministic C++20 performance with Eigen and Pinocchio.

## Decision

Implement orchestration, configuration, API, HAL coordination, and initial motion/telemetry services in Python (`src/xerxes/`), while reserving `native/` for C++20 libraries (Eigen, Pinocchio, Ruckig) exposed via `pybind11` and built via CMake when the motion phase begins. Separate CPU-heavy tasks using Python `multiprocessing` and bounded IPC queues rather than introducing distributed middleware during initialization.

## Consequences

- Phase 1 builds and runs on Windows, Linux, and Raspberry Pi without requiring a C++ robotics toolchain upfront.
- Heavy math modules can migrate incrementally behind Python HAL/motion interfaces into `native/` without breaking API or UI contracts.
