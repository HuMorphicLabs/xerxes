"""Mock HAL backend producing clearly labeled synthetic 22-DOF telemetry."""

from __future__ import annotations

import math
import time

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.actuator import JointStateSnapshot
from xerxes.hal.interfaces.imu import ImuSample
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.safety.states import StopMode


class MockRobotBackend(RobotBackend):
    """Synthetic development backend that never touches physical hardware."""

    def __init__(self, config: RobotConfigBundle) -> None:
        self._config = config
        self._connected = False
        self._armed = False
        self._start_monotonic = time.monotonic()
        self._commanded_deg: dict[str, float] = {j.name: 0.0 for j in config.joints}
        self._capabilities = BackendCapabilities(
            backend_id="mock",
            display_name="Mock Synthetic Robot",
            profile=config.profile_config.profile.value,
            simulated=True,
            hardware_connected=False,
            supports_position_feedback=False,
            supports_velocity_feedback=False,
            supports_torque_enable=True,
            supports_imu=True,
            supported_stop_modes=[StopMode.SOFTWARE_STOP, StopMode.CONTROLLED_STOP],
            dof_count=config.dof_total,
            target_command_rate_hz=float(config.profile_config.telemetry_rate_hz),
            notes="Synthetic telemetry only; measured_deg remains null because feedback is absent.",
        )

    @property
    def capabilities(self) -> BackendCapabilities:
        return self._capabilities

    async def connect(self) -> None:
        self._connected = True
        self._armed = False

    async def disconnect(self) -> None:
        self._armed = False
        self._connected = False

    async def arm(self) -> None:
        self._armed = True

    def preview_servo(self, name: str, angle: float) -> None:
        self._commanded_deg[name] = angle

    def move(self, logical: dict[str, float], _targets: dict[str, float], _duration: int) -> None:
        if not self._armed:
            raise RuntimeError("Mock disarmed")
        self._commanded_deg.update(logical)

    async def disarm(self) -> None:
        self._armed = False

    async def stop(self, mode: StopMode) -> None:  # noqa: ARG002
        self._armed = False

    async def read_telemetry(self) -> RobotTelemetrySample:
        elapsed = time.monotonic() - self._start_monotonic
        joints: list[JointStateSnapshot] = []
        for joint in self._config.joints:
            # Subtle deterministic breathing oscillation only on estimated_deg while disarmed/idle
            # to keep synthetic motion visible without altering commanded setpoints.
            phase = elapsed * 0.8 + joint.index * 0.25
            estimated = round(math.sin(phase) * (2.5 if self._armed else 0.5), 3)
            joints.append(
                JointStateSnapshot(
                    name=joint.name,
                    group=joint.group,
                    index=joint.index,
                    axis=joint.axis,
                    commanded_deg=self._commanded_deg.get(joint.name, 0.0),
                    measured_deg=None,
                    estimated_deg=self._commanded_deg[joint.name] if self._armed else estimated,
                    feedback_available=False,
                    calibrated=joint.calibrated,
                    limits_deg=joint.limits_deg,
                    servo_channel=self._config.servo_mapping.get(joint.name),
                    simulated=True,
                )
            )

        imu = ImuSample(
            available=True,
            simulated=True,
            roll_deg=round(math.sin(elapsed * 0.5) * 0.6, 3),
            pitch_deg=round(math.cos(elapsed * 0.4) * 0.4, 3),
            yaw_deg=0.0,
            accel_mps2=(0.0, 0.0, 9.807),
            gyro_rps=(0.0, 0.0, 0.0),
        )
        return RobotTelemetrySample(
            backend_id=self._capabilities.backend_id,
            simulated=True,
            joints=joints,
            imu=imu,
        )

    async def discover_devices(self) -> list[DiscoveredDevice]:
        return [
            DiscoveredDevice(
                device_id="mock-humanoid-22dof",
                kind="virtual_robot",
                transport="in_memory",
                port=None,
                description="Simulated 22-DOF Xerxes mock backend (no physical hardware)",
                available=True,
                simulated=True,
            )
        ]
