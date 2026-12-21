"""Centralized safety supervisor gating arming, physical execution, and stops."""

from __future__ import annotations

from dataclasses import dataclass

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.safety.states import (
    InvalidStateTransitionError,
    RobotState,
    StopMode,
    validate_transition,
)


class SafetyBlockedError(RuntimeError):
    """Raised when safety invariants prohibit arming or actuator execution."""


@dataclass(frozen=True)
class SafetySnapshot:
    """Immutable view of safety supervisor state."""

    state: RobotState
    armed: bool
    physical_hardware_allowed: bool
    calibrated: bool
    fault_reason: str | None
    last_stop_mode: StopMode | None


class SafetySupervisor:
    """Enforces safe initialization (DISARMED), transition rules, and hardware locks."""

    def __init__(
        self,
        *,
        simulated: bool,
        calibrated: bool,
        allow_physical_hardware: bool,
        require_calibration_for_hardware: bool = True,
    ) -> None:
        self._state = RobotState.OFFLINE
        self._simulated = simulated
        self._calibrated = calibrated
        self._allow_physical_hardware = allow_physical_hardware
        self._require_calibration = require_calibration_for_hardware
        self._fault_reason: str | None = None
        self._last_stop_mode: StopMode | None = None

    @property
    def state(self) -> RobotState:
        return self._state

    @property
    def is_armed(self) -> bool:
        return self._state in {RobotState.ARMED, RobotState.EXECUTING}

    def snapshot(self) -> SafetySnapshot:
        return SafetySnapshot(
            state=self._state,
            armed=self.is_armed,
            physical_hardware_allowed=self._allow_physical_hardware,
            calibrated=self._calibrated,
            fault_reason=self._fault_reason,
            last_stop_mode=self._last_stop_mode,
        )

    def transition(self, target: RobotState, *, reason: str | None = None) -> RobotState:
        """Transition to `target` if permitted; never auto-arms."""
        validate_transition(self._state, target)
        if target == RobotState.FAULT:
            self._fault_reason = reason or "Unspecified safety fault"
        elif target == RobotState.DISARMED:
            self._fault_reason = None
        self._state = target
        return self._state

    def mark_connected_and_disarmed(self) -> RobotState:
        """Move from OFFLINE -> CONNECTED -> DISARMED without moving actuators."""
        if self._state == RobotState.OFFLINE:
            self.transition(RobotState.CONNECTED)
        if self._state == RobotState.CONNECTED:
            self.transition(RobotState.DISARMED)
        return self._state

    def set_calibration(self, ready: bool) -> None:
        if self.is_armed:
            raise SafetyBlockedError("Disarm before editing calibration")
        self._calibrated = ready

    def request_arm(
        self, scope: tuple[RobotConfigBundle, dict[str, int]] | None = None
    ) -> RobotState:
        """Gate arming on hardware enablement and calibration checks."""
        if not self._simulated:
            if not self._allow_physical_hardware:
                raise SafetyBlockedError(
                    "Physical hardware execution is disabled for this profile."
                )
            if scope is not None:
                config, selected = scope
                if not selected:
                    raise SafetyBlockedError("Select at least one verified servo")
                for name, channel in selected.items():
                    entry = config.calibration_entries.get(name)
                    if (
                        not entry
                        or not entry.verified
                        or not entry.official_id
                        or not entry.angles_deg
                        or config.servo_mapping.get(name) != channel
                        or not 1 <= channel <= 24
                        or list(config.servo_mapping.values()).count(channel) != 1
                    ):
                        raise SafetyBlockedError(
                            f"Verify the saved calibration and wiring for {name}"
                        )
            elif self._require_calibration and not self._calibrated:
                raise SafetyBlockedError(
                    "Cannot arm physical actuators while robot calibration is unverified."
                )
        if self._state != RobotState.DISARMED:
            raise InvalidStateTransitionError(
                f"Arming requires DISARMED state, current state is {self._state.value}"
            )
        return self.transition(RobotState.ARMED)

    def request_disarm(self) -> RobotState:
        """Return safely to DISARMED."""
        if self._state in {RobotState.ARMED, RobotState.EXECUTING, RobotState.STOPPING}:
            return self.transition(RobotState.DISARMED)
        if self._state == RobotState.DISARMED:
            return self._state
        raise InvalidStateTransitionError(f"Cannot disarm from state {self._state.value}")

    def trigger_stop(self, mode: StopMode, reason: str = "Operator stop requested") -> RobotState:
        """Execute a stop transition appropriate to the requested stop mode."""
        self._last_stop_mode = mode
        if mode == StopMode.PHYSICAL_EMERGENCY_STOP:
            return self.transition(RobotState.FAULT, reason=reason)
        if self._state in {RobotState.ARMED, RobotState.EXECUTING}:
            self.transition(RobotState.STOPPING)
            return self.transition(RobotState.DISARMED)
        if self._state in {RobotState.CONNECTED, RobotState.OFFLINE}:
            return self.mark_connected_and_disarmed()
        return self._state
