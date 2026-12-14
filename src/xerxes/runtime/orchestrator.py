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
from xerxes.configuration.loader import load_robot_config
from xerxes.configuration.settings import RobotConfigBundle, XerxesSettings
from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend, RobotTelemetrySample
from xerxes.hal.registry import create_default_registry, scan_serial_ports_passively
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
            await self._backend.connect()
            self.state_machine.connect_disarmed()
            self._latest_telemetry = await self._backend.read_telemetry()
        except NotImplementedError as exc:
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

    async def arm(self) -> RobotState:
        """Request robot arming via safety supervisor."""
        new_state = self.state_machine.arm()
        await self._backend.arm()
        return new_state

    async def disarm(self) -> RobotState:
        """Return robot to DISARMED state."""
        new_state = self.state_machine.disarm()
        await self._backend.disarm()
        return new_state

    async def trigger_stop(self, mode: StopMode, reason: str = "Operator stop") -> RobotState:
        """Execute safety stop without blocking."""
        await self._backend.stop(mode)
        return self.state_machine.stop(mode, reason=reason)

    async def discover_devices(self) -> list[DiscoveredDevice]:
        """Enumerate virtual backend devices and passive OS serial ports."""
        backend_devices = await self._backend.discover_devices()
        serial_devices = scan_serial_ports_passively()
        return [*backend_devices, *serial_devices]

    def subscribe_telemetry(self, maxsize: int = 32) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=maxsize)
        self._telemetry_subscribers.add(queue)
        return queue

    def unsubscribe_telemetry(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._telemetry_subscribers.discard(queue)

    def _format_telemetry_packet(self, sample: RobotTelemetrySample) -> dict[str, Any]:
        return {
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
        interval = 1.0 / float(self.config.profile_config.telemetry_rate_hz)
        while self._running:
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
