"""Placeholder Webots HAL backend (Phase 2)."""

from __future__ import annotations

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.safety.states import StopMode


class WebotsRobotBackend(RobotBackend):
    """Reserved HAL backend for Webots physics simulation bridge."""

    def __init__(self, config: RobotConfigBundle) -> None:
        self._capabilities = BackendCapabilities(
            backend_id="webots",
            display_name="Webots Simulation Bridge (Not Implemented)",
            profile=config.profile_config.profile.value,
            simulated=True,
            hardware_connected=False,
            supports_position_feedback=True,
            supports_velocity_feedback=False,
            supports_torque_enable=True,
            supports_imu=True,
            supported_stop_modes=[StopMode.SOFTWARE_STOP, StopMode.CONTROLLED_STOP],
            dof_count=config.dof_total,
            target_command_rate_hz=float(config.profile_config.telemetry_rate_hz),
            notes="Webots bridge requires importing existing Webots world/controller assets.",
        )

    @property
    def capabilities(self) -> BackendCapabilities:
        return self._capabilities

    async def connect(self) -> None:
        raise NotImplementedError(
            "WebotsRobotBackend is reserved for Phase 2 after Webots asset integration."
        )

    async def disconnect(self) -> None:
        return None

    async def arm(self) -> None:
        raise NotImplementedError("WebotsRobotBackend is not implemented yet.")

    async def disarm(self) -> None:
        return None

    async def stop(self, mode: StopMode) -> None:  # noqa: ARG002
        return None

    async def read_telemetry(self) -> RobotTelemetrySample:
        raise NotImplementedError("WebotsRobotBackend is not implemented yet.")

    async def discover_devices(self) -> list[DiscoveredDevice]:
        return []
