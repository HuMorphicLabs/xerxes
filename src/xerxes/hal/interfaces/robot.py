"""Unified Robot HAL backend contract and telemetry payload."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime

from pydantic import BaseModel, Field

from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.actuator import JointStateSnapshot
from xerxes.hal.interfaces.imu import ImuSample
from xerxes.safety.states import StopMode


class DiscoveredDevice(BaseModel):
    """Passive device discovery metadata (no commands transmitted)."""

    device_id: str
    kind: str
    transport: str
    port: str | None = None
    description: str
    available: bool
    simulated: bool = False


class RobotTelemetrySample(BaseModel):
    """Complete telemetry sample returned by a HAL backend."""

    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    backend_id: str
    simulated: bool
    joints: list[JointStateSnapshot]
    imu: ImuSample


class RobotBackend(ABC):
    """Abstract base class for all Xerxes HAL backends."""

    @property
    @abstractmethod
    def capabilities(self) -> BackendCapabilities:
        """Return static capability advertisement for this backend."""

    @abstractmethod
    async def connect(self) -> None:
        """Initialize backend connection without moving actuators."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Cleanly release backend resources."""

    @abstractmethod
    async def arm(self) -> None:
        """Enable actuator output when allowed by the safety supervisor."""

    @abstractmethod
    async def disarm(self) -> None:
        """Disable actuator output and hold safe state."""

    @abstractmethod
    async def stop(self, mode: StopMode) -> None:
        """Execute backend-specific stop action."""

    @abstractmethod
    async def read_telemetry(self) -> RobotTelemetrySample:
        """Read current joint and IMU telemetry."""

    @abstractmethod
    async def discover_devices(self) -> list[DiscoveredDevice]:
        """Passively enumerate reachable devices or virtual endpoints."""
