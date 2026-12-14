"""Pydantic schemas for Xerxes REST API v1."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.actuator import JointStateSnapshot
from xerxes.hal.interfaces.imu import ImuSample
from xerxes.hal.interfaces.robot import DiscoveredDevice
from xerxes.safety.states import RobotState, StopMode


class HealthResponse(BaseModel):
    """Liveness probe response."""

    status: str = "ok"
    service: str = "xerxes-runtime"
    version: str
    protocol_version: str
    robot_state: RobotState
    simulated: bool
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


class VersionResponse(BaseModel):
    """Version and compatibility metadata."""

    name: str = "xerxes"
    version: str
    protocol_version: str
    python_version: str
    platform: str


class StatusResponse(BaseModel):
    """Runtime status snapshot."""

    robot_name: str
    robot_model: str
    profile: str
    backend: str
    robot_state: RobotState
    armed: bool
    simulated: bool
    calibrated: bool
    physical_hardware_allowed: bool
    fault_reason: str | None = None
    last_stop_mode: StopMode | None = None
    active_control_owner: str | None = None
    uptime_s: float
    dof_total: int


class DeviceDiscoveryResponse(BaseModel):
    """Passive discovery response."""

    profile: str
    devices: list[DiscoveredDevice]


class CapabilitiesResponse(BaseModel):
    """HAL capability advertisement."""

    capabilities: BackendCapabilities


class JointsResponse(BaseModel):
    """Current 22-DOF joint snapshot and IMU state."""

    simulated: bool
    robot_state: RobotState
    calibrated: bool
    imu: ImuSample
    joints: list[JointStateSnapshot]


class SafetyStopRequest(BaseModel):
    """Safety stop request payload."""

    mode: StopMode = StopMode.SOFTWARE_STOP
    reason: str = "Operator requested stop"


class SafetyActionResponse(BaseModel):
    """Result of arm, disarm, or stop request."""

    robot_state: RobotState
    armed: bool
    message: str


class DiagnosticsResponse(BaseModel):
    """Host and runtime diagnostics snapshot."""

    diagnostics: dict[str, Any]
