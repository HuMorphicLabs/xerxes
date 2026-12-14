"""Actuator HAL interface and joint telemetry snapshot model."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel


class JointStateSnapshot(BaseModel):
    """Telemetry representation for a single robot joint.

    Explicitly separates `commanded_deg`, `measured_deg`, and `estimated_deg`
    so unmeasured feedback is never misrepresented as physical sensor truth.
    """

    name: str
    group: str
    index: int
    axis: str
    commanded_deg: float | None = None
    measured_deg: float | None = None
    estimated_deg: float | None = None
    feedback_available: bool = False
    calibrated: bool = False
    limits_deg: tuple[float, float] | None = None
    servo_channel: int | None = None
    simulated: bool = False


class ActuatorBackend(Protocol):
    """Protocol for 22-DOF joint actuation backends."""

    def read_joint_states(self) -> list[JointStateSnapshot]:
        """Return the latest 22 joint snapshots."""
        ...

    def apply_joint_targets(self, targets_deg: dict[str, float]) -> None:
        """Apply commanded joint angles in degrees (only when armed)."""
        ...
