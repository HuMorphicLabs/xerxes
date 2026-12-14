"""Hardware Abstraction Layer (HAL) capability declarations."""

from __future__ import annotations

from pydantic import BaseModel, Field

from xerxes.safety.states import StopMode


class BackendCapabilities(BaseModel):
    """Explicit capability advertisement exposed by a HAL backend."""

    backend_id: str
    display_name: str
    profile: str
    simulated: bool
    hardware_connected: bool
    supports_position_feedback: bool = False
    supports_velocity_feedback: bool = False
    supports_torque_enable: bool = False
    supports_imu: bool = False
    supported_stop_modes: list[StopMode] = Field(
        default_factory=lambda: [StopMode.SOFTWARE_STOP]
    )
    dof_count: int = 22
    target_command_rate_hz: float = 10.0
    notes: str = ""
