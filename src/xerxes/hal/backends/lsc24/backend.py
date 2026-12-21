"""LSC serial HAL. Disarmed until explicit runtime authorization.."""

from __future__ import annotations

import struct

import serial

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.hal.backends.lsc24.hid_transport import SIZE, HidPort
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.actuator import JointStateSnapshot
from xerxes.hal.interfaces.imu import ImuSample
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.safety.states import StopMode
from xerxes.safety.supervisor import SafetyBlockedError


class Lsc24RobotBackend(RobotBackend):
    """Serial HAL backend for Hiwonder LSC-24CH serial servo controller."""

    def __init__(self, config: RobotConfigBundle) -> None:
        self.config = config
        self.port: serial.Serial | HidPort | None = None
        self.armed = False
        self.selected = frozenset[str]()
        self.commanded: dict[str, float] = {}
        self._capabilities = BackendCapabilities(
            backend_id="lsc24",
            display_name="Hiwonder LSC-24CH",
            profile=config.profile_config.profile.value,
            simulated=False,
            hardware_connected=False,
            supports_position_feedback=False,
            supports_velocity_feedback=False,
            supports_torque_enable=False,
            supports_imu=False,
            supported_stop_modes=[
                StopMode.SOFTWARE_STOP,
            ],
            dof_count=config.dof_total,
            target_command_rate_hz=10.0,
            notes="Commanded angles only. Software stop cancels future frames.",
        )

    @property
    def capabilities(self) -> BackendCapabilities:
        return self._capabilities

    async def connect(self) -> None:
        profile = self.config.profile_config
        port = profile.serial.get("port")
        if not profile.allow_physical_hardware or not isinstance(port, str) or not port:
            raise NotImplementedError("Desktop serial port or hardware permission missing")
        self.port = (
            HidPort(port)
            if port.startswith("hid:")
            else serial.Serial(port, 9600, write_timeout=0.2)
        )
        self._capabilities = self._capabilities.model_copy(update={"hardware_connected": True})

    async def disconnect(self) -> None:
        await self.disarm()
        if self.port:
            self.port.close()
            self.port = None
        self._capabilities = self._capabilities.model_copy(update={"hardware_connected": False})

    async def arm(self) -> None:
        channels = [c for c in self.config.servo_mapping.values() if c is not None]
        if (
            not self.port
            or not self.config.calibrated
            or not self.config.mapping_verified
            or not channels
            or len(set(channels)) != len(channels)
        ):
            raise SafetyBlockedError("Check serial connection, calibration and unique LSC IDs")
        self.armed = True

    async def arm_selected(self, selected: dict[str, int]) -> None:
        if not self.port or not self.config.profile_config.allow_physical_hardware or not selected:
            raise SafetyBlockedError("Connect the LSC and choose verified motors")
        for name, ch in selected.items():
            entry = self.config.calibration_entries.get(name)
            if (
                not entry
                or not entry.verified
                or not entry.angles_deg
                or self.config.servo_mapping.get(name) != ch
            ):
                raise SafetyBlockedError("Verify each selected actuator")
            self.packet({name: entry.angles_deg[1]}, 1000)
        self.selected = frozenset(selected)
        self.armed = True

    async def disarm(self) -> None:
        self.armed = False
        self.selected = frozenset[str]()

    async def stop(self, _mode: StopMode) -> None:
        await self.disarm()

    def bench_pulse(self, name: str, channel: int, pulse: int) -> None:
        """One timed pulse authorization, independent of whole-robot playback."""
        if (
            self.armed
            or not self.port
            or not self.config.profile_config.allow_physical_hardware
            or not 1 <= channel <= 24
            or not 500 <= pulse <= 2500
        ):
            raise ValueError("Bench test requires a connected, idle LSC and valid channel")
        self._write_single(name, channel, pulse)

    def test_servo(self, name: str, pulse: int) -> None:
        channel = self.config.servo_mapping[name]
        entry = self.config.calibration_entries[name]
        low, mid, high = entry.min_pulse_us, entry.neutral_pulse_us, entry.max_pulse_us
        if (
            not self.armed
            or (self.selected and name not in self.selected)
            or not self.port
            or not entry.verified
            or channel is None
            or low is None
            or mid is None
            or high is None
            or not 500 <= low < mid < high <= 2500
            or not low <= pulse <= high
        ):
            raise ValueError("Servo test unavailable")
        self._write_single(name, channel, pulse)

    def _write_single(self, name: str, channel: int, pulse: int) -> None:
        if name in ("neck_left", "neck_right") or any(
            k in ("neck_left", "neck_right") and ch == channel
            for k, ch in self.config.servo_mapping.items()
        ):
            raise ValueError("Physical neck calibration is locked")
        if not self.port:
            raise ValueError("LSC disconnected")
        frame = struct.pack("<BBBBBHBH", 85, 85, 8, 3, 1, 1000, channel, pulse)
        if self.port.write(frame) != len(frame):
            raise OSError("Incomplete LSC test frame")
        self.commanded.pop(name, None)

    def packet(self, targets: dict[str, float], duration: int) -> bytes:
        if self.selected and not self.selected.issuperset(targets):
            raise ValueError("Motion contains motors outside the armed selection")
        if not targets or not 100 <= duration <= 30000:
            raise ValueError("Invalid pose or duration")
        frame = bytearray(
            struct.pack("<BBBBBH", 85, 85, 5 + 3 * len(targets), 3, len(targets), duration)
        )
        for name, angle in targets.items():
            entry = self.config.calibration_entries[name]
            channel = self.config.servo_mapping[name]
            angles = entry.angles_deg
            low, mid, high = entry.min_pulse_us, entry.neutral_pulse_us, entry.max_pulse_us
            if (
                not entry.verified
                or channel is None
                or not 1 <= channel <= 24
                or not angles
                or not angles[0] < angles[1] < angles[2]
                or not angles[0] <= angle <= angles[2]
                or low is None
                or mid is None
                or high is None
                or not 500 <= low < mid < high <= 2500
            ):
                raise ValueError(f"{name}: verify channel, angles and PWM anchors")
            end, pulse = (angles[0], low) if angle < angles[1] else (angles[2], high)
            target = round(mid + (angle - angles[1]) * (pulse - mid) / (end - angles[1]))
            frame.extend(struct.pack("<BH", channel, target))
        if isinstance(self.port, HidPort) and len(frame) > SIZE:
            raise ValueError("USB HID supports up to 19 servo targets per frame")
        return bytes(frame)

    def move(self, logical: dict[str, float], targets: dict[str, float], duration: int) -> None:
        if not self.armed or not self.port:
            raise SafetyBlockedError("LSC disarmed")
        if any(k.startswith("neck_") for k in targets) and not (
            self.selected == {"neck_yaw"} and set(targets) == {"neck_yaw"}
        ):
            raise ValueError("Neck workspace is unverified")
        frame = self.packet(targets, duration)
        if self.port.write(frame) != len(frame):
            raise OSError("Incomplete LSC frame")
        self.commanded.update(logical)

    async def read_telemetry(self) -> RobotTelemetrySample:
        joints = [
            JointStateSnapshot(
                name=j.name,
                group=j.group,
                index=j.index,
                axis=j.axis,
                commanded_deg=self.commanded.get(j.name),
                calibrated=j.calibrated,
                servo_channel=self.config.servo_mapping.get(j.name),
            )
            for j in self.config.joints
        ]
        return RobotTelemetrySample(
            backend_id="lsc24", simulated=False, joints=joints, imu=ImuSample()
        )

    async def discover_devices(self) -> list[DiscoveredDevice]:
        return []
