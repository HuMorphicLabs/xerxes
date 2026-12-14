"""Placeholder Hiwonder LSC-24CH HAL backend (physical hardware disabled in Phase 1)."""

from __future__ import annotations

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.safety.states import StopMode


class Lsc24RobotBackend(RobotBackend):
    """Reserved HAL backend for Hiwonder LSC-24CH serial servo controller."""

    def __init__(self, config: RobotConfigBundle) -> None:
        self._capabilities = BackendCapabilities(
            backend_id="lsc24",
            display_name="Hiwonder LSC-24CH (Hardware Disabled in Phase 1)",
            profile=config.profile_config.profile.value,
            simulated=False,
            hardware_connected=False,
            supports_position_feedback=False,
            supports_velocity_feedback=False,
            supports_torque_enable=False,
            supports_imu=False,
            supported_stop_modes=[
                StopMode.SOFTWARE_STOP,
                StopMode.ACTUATOR_POWER_ISOLATION,
                StopMode.PHYSICAL_EMERGENCY_STOP,
            ],
            dof_count=config.dof_total,
            target_command_rate_hz=10.0,
            notes="Physical serial servo transmission is intentionally disabled in Phase 1.",
        )

    @property
    def capabilities(self) -> BackendCapabilities:
        return self._capabilities

    async def connect(self) -> None:
        raise NotImplementedError(
            "Lsc24RobotBackend physical control is disabled until calibration is verified."
        )

    async def disconnect(self) -> None:
        return None

    async def arm(self) -> None:
        raise NotImplementedError("Lsc24RobotBackend physical arming is disabled in Phase 1.")

    async def disarm(self) -> None:
        return None

    async def stop(self, mode: StopMode) -> None:  # noqa: ARG002
        return None

    async def read_telemetry(self) -> RobotTelemetrySample:
        raise NotImplementedError("Lsc24RobotBackend is disabled in Phase 1.")

    async def discover_devices(self) -> list[DiscoveredDevice]:
        return []
