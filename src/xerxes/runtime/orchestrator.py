"""Central runtime orchestrator owning the HAL backend, telemetry, and diagnostics."""

from __future__ import annotations

import asyncio
import contextlib
import platform
import time
from datetime import UTC, datetime
from typing import Any

import psutil
import structlog

from xerxes import PROTOCOL_VERSION, __version__
from xerxes.configuration.bench import Bench, Wiring
from xerxes.configuration.loader import load_robot_config
from xerxes.configuration.settings import OperatingProfile, RobotConfigBundle, XerxesSettings
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.hal.registry import create_default_registry, scan_controller_devices
from xerxes.runtime.command_bus import CommandBus
from xerxes.runtime.event_bus import EventBus
from xerxes.runtime.state_machine import RuntimeStateMachine
from xerxes.safety.states import RobotState, StopMode
from xerxes.safety.supervisor import SafetySnapshot, SafetySupervisor
from xerxes.telemetry.logging import LogStreamBuffer

logger = structlog.get_logger(__name__)


class RuntimeOrchestrator:
    """Single-owner runtime coordinating HAL, safety, telemetry, and diagnostics."""

    def __init__(
        self,
        settings: XerxesSettings,
        *,
        log_buffer: LogStreamBuffer | None = None,
    ) -> None:
        self.settings = settings
        self.config: RobotConfigBundle = load_robot_config(
            config_dir=settings.resolved_config_dir(),
            profile=settings.profile,
        )
        self.log_buffer = log_buffer or LogStreamBuffer()
        self.event_bus = EventBus(history_size=256)
        self.motion_busy = False
        self.motion_epoch = 0
        self._missing_scans = 0
        self._playback: tuple[str, float, int, int] | None = None
        self.command_bus = CommandBus(stale_max_age_ms=self.config.stale_command_max_age_ms)

        self._registry = create_default_registry()
        self._backend: RobotBackend = self._registry.create(
            self.config.profile_config.hal_backend, self.config
        )
        self._supervisor = SafetySupervisor(
            simulated=self._backend.capabilities.simulated,
            calibrated=self.config.calibrated,
            allow_physical_hardware=self.config.profile_config.allow_physical_hardware,
            require_calibration_for_hardware=self.config.require_calibration_for_hardware,
        )
        self.state_machine = RuntimeStateMachine(self._supervisor, self.event_bus)

        self._started_monotonic = time.monotonic()
        self._telemetry_sequence = 0
        self._latest_telemetry: RobotTelemetrySample | None = None
        self._latest_diagnostics: dict[str, Any] = {}
        self._telemetry_subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._tasks: list[asyncio.Task[None]] = []
        self._running = False

    @property
    def capabilities(self) -> BackendCapabilities:
        return self._backend.capabilities

    @property
    def robot_state(self) -> RobotState:
        return self.state_machine.state

    @property
    def uptime_s(self) -> float:
        return round(time.monotonic() - self._started_monotonic, 3)

    def safety_snapshot(self) -> SafetySnapshot:
        return self.state_machine.snapshot()

    def latest_telemetry_packet(self) -> dict[str, Any] | None:
        if self._latest_telemetry is None:
            return None
        return self._format_telemetry_packet(self._latest_telemetry)

    def latest_diagnostics(self) -> dict[str, Any]:
        return dict(self._latest_diagnostics)

    async def start(self) -> None:
        """Connect HAL backend (staying DISARMED) and start telemetry/diagnostics loops."""
        if self._running:
            return
        self._running = True
        logger.info(
            "runtime.starting",
            profile=self.settings.profile.value,
            backend=self.capabilities.backend_id,
            simulated=self.capabilities.simulated,
        )

        try:
            if self.capabilities.backend_id != "lsc24":
                await self._backend.connect()
                self.state_machine.connect_disarmed()
            self._latest_telemetry = await self._backend.read_telemetry()
        except (NotImplementedError, OSError) as exc:
            self._supervisor.transition(RobotState.FAULT, reason=str(exc))
            self.event_bus.publish(
                category="hal.unavailable",
                severity="warning",
                message=str(exc),
                details={"backend": self.capabilities.backend_id},
            )
            logger.warning("runtime.backend_unavailable", reason=str(exc))

        self._refresh_diagnostics()
        self._tasks = [
            asyncio.create_task(self._telemetry_loop(), name="xerxes-telemetry-loop"),
            asyncio.create_task(self._diagnostics_loop(), name="xerxes-diagnostics-loop"),
        ]

    async def stop_runtime(self) -> None:
        """Stop background loops, disarm, and disconnect backend cleanly."""
        self._running = False
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._tasks.clear()

        with contextlib.suppress(Exception):
            await self._backend.disarm()
            await self._backend.disconnect()
        if self.robot_state != RobotState.OFFLINE:
            with contextlib.suppress(Exception):
                self._supervisor.transition(RobotState.OFFLINE)
        logger.info("runtime.stopped")

    def preview_neck(self, axis: str, angle: float) -> None:
        from xerxes.hal.backends.mock.backend import MockRobotBackend

        if (
            not isinstance(self._backend, MockRobotBackend)
            or self.robot_state != RobotState.DISARMED
        ):
            raise ValueError("Only disarmed mock preview is available")
        self._backend.preview_servo(axis, angle)

    def save_calibration(self, bench: Bench) -> None:
        if self.motion_busy or self.safety_snapshot().armed:
            raise ValueError("Disarm and end playback before saving")
        candidate = self.config.model_copy(deep=True)
        bench.apply(candidate)
        bench.save(self.settings.resolved_config_dir())
        bench.apply(self.config)
        self._supervisor.set_calibration(self.config.calibrated)

    def validate_row(self, name: str, row: Wiring) -> Bench:
        if name not in self.config.servo_mapping:
            raise ValueError("Unknown actuator")
        rows = {
            key: Wiring(
                channel=self.config.servo_mapping[key],
                min_pulse_us=entry.min_pulse_us,
                neutral_pulse_us=entry.neutral_pulse_us,
                max_pulse_us=entry.max_pulse_us,
                verified=entry.verified,
            )
            for key, entry in self.config.calibration_entries.items()
        }
        rows[name] = row
        bench = Bench(rows=rows)
        bench.apply(self.config.model_copy(deep=True))
        return bench

    async def bench_test(self, name: str, row: Wiring, pulse: int, physical: bool) -> None:
        from xerxes.hal.backends.lsc24.backend import Lsc24RobotBackend
        from xerxes.hal.backends.mock.backend import MockRobotBackend

        if self.robot_state != RobotState.DISARMED or self.motion_busy:
            raise ValueError("Disarm motion control and wait for the previous move")
        self.validate_row(name, row)
        low, mid, high = row.min_pulse_us, row.neutral_pulse_us, row.max_pulse_us
        if (
            row.channel is None
            or low is None
            or mid is None
            or high is None
            or not low <= pulse <= high
        ):
            raise ValueError("Set a channel, ordered PWM limits and a pulse inside them")
        backend = self._backend
        if physical != isinstance(backend, Lsc24RobotBackend):
            raise ValueError("Backend changed. Reload calibration and confirm the test again")
        self.motion_busy = True
        try:
            if isinstance(backend, Lsc24RobotBackend):
                backend.bench_pulse(name, row.channel, pulse)
            elif isinstance(backend, MockRobotBackend):
                angles = self.config.calibration_entries[name].angles_deg
                if angles:
                    end, limit = (low, angles[0]) if pulse < mid else (high, angles[2])
                    backend.preview_servo(
                        name, angles[1] + (pulse - mid) * (limit - angles[1]) / (end - mid)
                    )
            else:
                raise ValueError("Use the mock or LSC profile")
            await asyncio.sleep(1)
        except OSError as exc:
            self._supervisor.transition(RobotState.FAULT, reason=str(exc))
            raise ValueError(f"LSC write failed. {exc}") from exc
        finally:
            self.motion_busy = False

    async def test_servo(self, name: str, pulse: int) -> None:
        from xerxes.hal.backends.lsc24.backend import Lsc24RobotBackend
        from xerxes.hal.backends.mock.backend import MockRobotBackend

        if self.motion_busy or not self.safety_snapshot().armed:
            raise ValueError("Arm an idle runtime before testing")
        entry = self.config.calibration_entries.get(name)
        if not entry or not entry.verified or self.config.servo_mapping.get(name) is None:
            raise ValueError("Verify this servo before testing")
        low, high = entry.min_pulse_us, entry.max_pulse_us
        if low is None or high is None or not low <= pulse <= high:
            raise ValueError("Pulse outside saved bounds")
        self.motion_busy = True
        try:
            if isinstance(self._backend, Lsc24RobotBackend):
                self._backend.test_servo(name, pulse)
            elif isinstance(self._backend, MockRobotBackend):
                mid = entry.neutral_pulse_us
                if entry.angles_deg and mid and low < mid < high:
                    a, b, c = entry.angles_deg
                    endpoint, angle = (low, a) if pulse < mid else (high, c)
                    self._backend.move(
                        {name: b + (pulse - mid) * (angle - b) / (endpoint - mid)}, {}, 1000
                    )
            else:
                raise ValueError("Choose mock or LSC desktop")
            await asyncio.sleep(1)
        except OSError as exc:
            await self.disarm()
            raise ValueError("Controller test failed. Disarmed.") from exc
        finally:
            self.motion_busy = False

    async def play(self, frames: list[tuple[dict[str, float], int]], playback_id: str = "") -> None:
        from xerxes.hal.backends.lsc24.backend import Lsc24RobotBackend
        from xerxes.hal.backends.mock.backend import MockRobotBackend
        from xerxes.motion.poses import resolve

        backend = self._backend
        if not isinstance(backend, (MockRobotBackend, Lsc24RobotBackend)):
            raise ValueError("Select mock or LSC desktop")
        if self.motion_busy or not self.safety_snapshot().armed:
            raise ValueError("Playback requires an armed, idle runtime")
        epoch = self.motion_epoch
        plan: list[tuple[dict[str, float], dict[str, float], int]] = []
        for logical, duration in frames:
            if not logical and isinstance(backend, Lsc24RobotBackend) and backend.selected:
                plan.append(({}, {}, duration))
                continue
            physical = resolve(self.config, logical)
            if isinstance(backend, Lsc24RobotBackend):
                backend.packet(physical, duration)
            plan.append((logical, physical, duration))
        self.motion_busy = True
        try:
            offset = 0
            for logical, physical, duration in plan:
                if epoch != self.motion_epoch or not self.safety_snapshot().armed:
                    raise ValueError("Playback stopped")
                if logical:
                    backend.move(logical, physical, duration)
                started = time.monotonic()
                if playback_id:
                    self._playback = (playback_id, started, offset, duration)
                    if offset == 0 and self._latest_telemetry:
                        self._broadcast_telemetry(
                            self._format_telemetry_packet(self._latest_telemetry)
                        )
                offset += duration
                deadline = started + duration / 1000
                while time.monotonic() < deadline:
                    await asyncio.sleep(min(0.04, deadline - time.monotonic()))
                    if epoch != self.motion_epoch:
                        raise ValueError("Playback stopped")
        except OSError as exc:
            await self.disarm()
            raise ValueError(f"Controller write failed. Disarmed. {exc}") from exc
        finally:
            self._playback = None
            self.motion_busy = False

    async def arm_selected(self, selected: dict[str, int]) -> RobotState:
        from xerxes.hal.backends.lsc24.backend import Lsc24RobotBackend

        if self.motion_busy or not isinstance(self._backend, Lsc24RobotBackend):
            raise ValueError("Select an idle LSC")
        state = self.state_machine.arm((self.config, selected))
        try:
            await self._backend.arm_selected(selected)
        except Exception:
            self.state_machine.disarm()
            raise
        return state

    async def arm(self) -> RobotState:
        """Request robot arming via safety supervisor."""
        if self.motion_busy:
            from xerxes.safety.supervisor import SafetyBlockedError

            raise SafetyBlockedError("Wait for the current move to finish")
        new_state = self.state_machine.arm()
        try:
            await self._backend.arm()
        except Exception:
            self.state_machine.disarm()
            raise
        return new_state

    async def disarm(self) -> RobotState:
        """Return robot to DISARMED state."""
        self.motion_epoch += 1
        new_state = self.state_machine.disarm()
        await self._backend.disarm()
        return new_state

    async def trigger_stop(self, mode: StopMode, reason: str = "Operator stop") -> RobotState:
        """Execute safety stop without blocking."""
        self.motion_epoch += 1
        await self._backend.stop(mode)
        return self.state_machine.stop(mode, reason=reason)

    def connection(self) -> dict[str, object]:
        physical = self.capabilities.backend_id == "lsc24"
        return {
            "backend": self.capabilities.backend_id,
            "physical": physical,
            "port": self.config.profile_config.serial.get("port") if physical else None,
            "connected": physical and self.capabilities.hardware_connected,
            "busy": self.motion_busy,
            "selected": sorted(getattr(self._backend, "selected", ())),
            "state": self.robot_state.value,
            "error": self.safety_snapshot().fault_reason,
        }

    async def switch_connection(self, port: str | None) -> None:
        """Swap only idle backends. A failed open leaves the previous session intact."""
        if self.motion_busy or self.safety_snapshot().armed:
            raise ValueError("Stop motion and disarm before switching connections")
        if self.capabilities.backend_id not in {"lsc24", "mock"}:
            raise ValueError("Switching is available for desktop and mock sessions")
        if port and self.capabilities.hardware_connected and not self.capabilities.simulated:
            raise ValueError("Disconnect the current port first")
        if port and self.robot_state == RobotState.FAULT:
            raise ValueError("Disconnect before reconnecting")
        if self.safety_snapshot().last_stop_mode == StopMode.PHYSICAL_EMERGENCY_STOP:
            raise ValueError("Resolve the emergency stop and restart the runtime")
        target = OperatingProfile.DESKTOP
        self.motion_busy = True
        epoch = self.motion_epoch
        try:
            if port:
                devices = await asyncio.to_thread(scan_controller_devices)
                if not any(d.port == port and d.available for d in devices):
                    raise ValueError("Port unavailable. Refresh and select a detected port")
            config = load_robot_config(self.settings.resolved_config_dir(), target)
            profile = config.profile_config
            if profile.hal_backend != "lsc24":
                raise ValueError("Unexpected profile backend")
            profile.serial = {"port": port, "baudrate": 9600}
            profile.allow_physical_hardware = bool(port)
            candidate = self._registry.create(profile.hal_backend, config)
            if epoch != self.motion_epoch or not self._running:
                raise ValueError("Connection change cancelled")
            try:
                if port:
                    await candidate.connect()
                sample = await candidate.read_telemetry()
                await self._backend.disconnect()
            except BaseException:
                await candidate.disconnect()
                raise
            self.motion_epoch += 1
            self.config = config
            self.settings.profile = target
            self._backend = candidate
            self._missing_scans = 0
            self._supervisor = SafetySupervisor(
                simulated=candidate.capabilities.simulated,
                calibrated=config.calibrated,
                allow_physical_hardware=profile.allow_physical_hardware,
                require_calibration_for_hardware=config.require_calibration_for_hardware,
            )
            self.state_machine = RuntimeStateMachine(self._supervisor, self.event_bus)
            if port:
                self.state_machine.connect_disarmed()
            self.command_bus = CommandBus(stale_max_age_ms=config.stale_command_max_age_ms)
            self._latest_telemetry = sample
            self._telemetry_sequence += 1
            for queue in self._telemetry_subscribers:
                while not queue.empty():
                    queue.get_nowait()
            self._broadcast_telemetry(self._format_telemetry_packet(sample))
        finally:
            self.motion_busy = False

    async def discover_devices(self) -> list[DiscoveredDevice]:
        """Enumerate virtual backend devices and passive OS serial ports."""
        backend = self._backend
        backend_devices = await backend.discover_devices()
        controller_devices = await asyncio.to_thread(scan_controller_devices)
        port = self.connection()["port"]
        if (
            backend is self._backend
            and isinstance(port, str)
            and port.startswith("hid:")
            and self.capabilities.hardware_connected
        ):
            present = any(d.available and d.port == port for d in controller_devices)
            self._missing_scans = 0 if present else self._missing_scans + 1
            if self._missing_scans >= 2:
                self.motion_epoch += 1
                await backend.disconnect()
                if self.robot_state != RobotState.FAULT:
                    self._supervisor.transition(
                        RobotState.FAULT,
                        reason="USB HID lost. Disconnect, then reconnect the controller.",
                    )
        return [*backend_devices, *controller_devices]

    def subscribe_telemetry(self, maxsize: int = 32) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=maxsize)
        self._telemetry_subscribers.add(queue)
        return queue

    def unsubscribe_telemetry(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._telemetry_subscribers.discard(queue)

    def _format_telemetry_packet(self, sample: RobotTelemetrySample) -> dict[str, Any]:
        progress = None
        if self._playback:
            key, started, offset, duration = self._playback
            progress = {
                "id": key,
                "ms": offset + min(duration, int(1000 * (time.monotonic() - started))),
            }
        return {
            "playback": progress,
            "type": "telemetry",
            "protocol_version": PROTOCOL_VERSION,
            "runtime_version": __version__,
            "sequence": self._telemetry_sequence,
            "timestamp_utc": sample.timestamp_utc.isoformat(),
            "profile": self.settings.profile.value,
            "backend": sample.backend_id,
            "simulated": sample.simulated,
            "robot_state": self.robot_state.value,
            "joints": [j.model_dump() for j in sample.joints],
            "imu": sample.imu.model_dump(),
        }

    async def _telemetry_loop(self) -> None:
        while self._running:
            interval = 1.0 / float(self.config.profile_config.telemetry_rate_hz)
            loop_start = time.monotonic()
            if self.robot_state not in {RobotState.OFFLINE, RobotState.FAULT}:
                try:
                    sample = await self._backend.read_telemetry()
                    self._telemetry_sequence += 1
                    self._latest_telemetry = sample
                    packet = self._format_telemetry_packet(sample)
                    self._broadcast_telemetry(packet)
                except NotImplementedError:
                    pass
                except Exception as exc:
                    logger.exception("runtime.telemetry_error", error=str(exc))
            elapsed = time.monotonic() - loop_start
            await asyncio.sleep(max(0.005, interval - elapsed))

    def _broadcast_telemetry(self, packet: dict[str, Any]) -> None:
        for queue in list(self._telemetry_subscribers):
            if queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(packet)

    def _refresh_diagnostics(self) -> None:
        process = psutil.Process()
        mem = process.memory_info()
        self._latest_diagnostics = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "uptime_s": self.uptime_s,
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "cpu_percent": psutil.cpu_percent(interval=None),
            "process_rss_mb": round(mem.rss / (1024 * 1024), 2),
            "system_memory_percent": psutil.virtual_memory().percent,
            "telemetry_sequence": self._telemetry_sequence,
            "telemetry_subscribers": len(self._telemetry_subscribers),
            "active_control_owner": self.command_bus.active_owner,
        }

    async def _diagnostics_loop(self) -> None:
        interval = 1.0 / float(self.config.profile_config.diagnostics_rate_hz)
        while self._running:
            self._refresh_diagnostics()
            await asyncio.sleep(interval)
