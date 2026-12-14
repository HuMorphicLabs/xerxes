"""Placeholder ESP32 real-time HAL backend (future embedded phase)."""

from __future__ import annotations

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.safety.states import StopMode


class Esp32RobotBackend(RobotBackend):
    """Reserved HAL backend for future ESP32 real-time controller."""

    def __init__(self, config: RobotConfigBundle) -> None:
        self._capabilities = BackendCapabilities(
            backend_id="esp32",
            display_name="ESP32 Real-Time Bridge (Reserved)",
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
            target_command_rate_hz=30.0,
            notes="Reserved for future ESP32 FreeRTOS controller integration.",
        )

    @property
    def capabilities(self) -> BackendCapabilities:
        return self._capabilities

    async def connect(self) -> None:
        raise NotImplementedError("Esp32RobotBackend is reserved for future embedded integration.")

    async def disconnect(self) -> None:
        return None

    async def arm(self) -> None:
        raise NotImplementedError("Esp32RobotBackend is not implemented yet.")

    async def disarm(self) -> None:
        return None

    async def stop(self, mode: StopMode) -> None:  # noqa: ARG002
        return None

    async def read_telemetry(self) -> RobotTelemetrySample:
        raise NotImplementedError("Esp32RobotBackend is not implemented yet.")

    async def discover_devices(self) -> list[DiscoveredDevice]:
        return []
