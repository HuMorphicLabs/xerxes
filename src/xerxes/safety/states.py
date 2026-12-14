"""Robot safety states, stop primitives, and transition validation."""

from __future__ import annotations

from enum import StrEnum


class RobotState(StrEnum):
    """Authoritative operational state machine for Xerxes."""

    OFFLINE = "OFFLINE"
    CONNECTED = "CONNECTED"
    DISARMED = "DISARMED"
    ARMED = "ARMED"
    EXECUTING = "EXECUTING"
    STOPPING = "STOPPING"
    FAULT = "FAULT"


class StopMode(StrEnum):
    """Explicit stop classifications with distinct physical semantics."""

    SOFTWARE_STOP = "software_stop"
    CONTROLLED_STOP = "controlled_stop"
    ACTUATOR_POWER_ISOLATION = "actuator_power_isolation"
    PHYSICAL_EMERGENCY_STOP = "physical_emergency_stop"


VALID_TRANSITIONS: dict[RobotState, frozenset[RobotState]] = {
    RobotState.OFFLINE: frozenset({RobotState.CONNECTED, RobotState.DISARMED, RobotState.FAULT}),
    RobotState.CONNECTED: frozenset({RobotState.DISARMED, RobotState.OFFLINE, RobotState.FAULT}),
    RobotState.DISARMED: frozenset({RobotState.ARMED, RobotState.OFFLINE, RobotState.FAULT}),
    RobotState.ARMED: frozenset(
        {RobotState.EXECUTING, RobotState.DISARMED, RobotState.STOPPING, RobotState.FAULT}
    ),
    RobotState.EXECUTING: frozenset({RobotState.ARMED, RobotState.STOPPING, RobotState.FAULT}),
    RobotState.STOPPING: frozenset({RobotState.DISARMED, RobotState.FAULT}),
    RobotState.FAULT: frozenset({RobotState.DISARMED, RobotState.OFFLINE}),
}


class InvalidStateTransitionError(RuntimeError):
    """Raised when a requested safety state transition is invalid."""


def validate_transition(current: RobotState, target: RobotState) -> None:
    """Validate whether `current -> target` is permitted by the safety state machine."""
    if current == target:
        return
    allowed = VALID_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidStateTransitionError(
            f"State transition {current.value} -> {target.value} is not permitted"
        )
