"""IMU HAL interface and sample model."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel


class ImuSample(BaseModel):
    """9-axis IMU telemetry representation."""

    available: bool = False
    simulated: bool = False
    roll_deg: float | None = None
    pitch_deg: float | None = None
    yaw_deg: float | None = None
    accel_mps2: tuple[float, float, float] | None = None
    gyro_rps: tuple[float, float, float] | None = None


class ImuBackend(Protocol):
    """Protocol for IMU sensor providers."""

    def read_imu(self) -> ImuSample:
        """Return latest IMU sample or an unavailable placeholder."""
        ...
