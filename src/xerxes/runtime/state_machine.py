"""Runtime state machine adapter publishing transitions to the EventBus."""

from __future__ import annotations

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.runtime.event_bus import EventBus
from xerxes.safety.states import RobotState, StopMode
from xerxes.safety.supervisor import SafetySnapshot, SafetySupervisor


class RuntimeStateMachine:
    """Coordinates SafetySupervisor transitions with EventBus notifications."""

    def __init__(self, supervisor: SafetySupervisor, event_bus: EventBus) -> None:
        self._supervisor = supervisor
        self._event_bus = event_bus

    @property
    def state(self) -> RobotState:
        return self._supervisor.state

    def snapshot(self) -> SafetySnapshot:
        return self._supervisor.snapshot()

    def connect_disarmed(self) -> RobotState:
        previous = self._supervisor.state
        current = self._supervisor.mark_connected_and_disarmed()
        if current != previous:
            self._event_bus.publish(
                category="safety.state",
                severity="info",
                message=f"Robot initialized in {current.value} state",
                details={"previous": previous.value, "current": current.value},
            )
        return current

    def arm(self, scope: tuple[RobotConfigBundle, dict[str, int]] | None = None) -> RobotState:
        previous = self._supervisor.state
        current = self._supervisor.request_arm(scope)
        self._event_bus.publish(
            category="safety.state",
            severity="warning",
            message=f"State transitioned {previous.value} -> {current.value}",
            details={"previous": previous.value, "current": current.value},
        )
        return current

    def disarm(self) -> RobotState:
        previous = self._supervisor.state
        current = self._supervisor.request_disarm()
        if current != previous:
            self._event_bus.publish(
                category="safety.state",
                severity="info",
                message=f"State transitioned {previous.value} -> {current.value}",
                details={"previous": previous.value, "current": current.value},
            )
        return current

    def stop(self, mode: StopMode, reason: str) -> RobotState:
        previous = self._supervisor.state
        current = self._supervisor.trigger_stop(mode, reason=reason)
        self._event_bus.publish(
            category="safety.stop",
            severity="critical" if mode == StopMode.PHYSICAL_EMERGENCY_STOP else "warning",
            message=f"Stop triggered ({mode.value}): {reason}",
            details={
                "stop_mode": mode.value,
                "previous": previous.value,
                "current": current.value,
            },
        )
        return current
