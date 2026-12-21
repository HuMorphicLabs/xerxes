"""HAL backend registry and passive serial port discovery."""

from __future__ import annotations

from collections.abc import Callable

from serial.tools import list_ports

from xerxes.configuration.settings import RobotConfigBundle
from xerxes.hal.backends.lsc24 import Lsc24RobotBackend
from xerxes.hal.backends.lsc24.hid_transport import discover
from xerxes.hal.backends.mock import MockRobotBackend
from xerxes.hal.backends.webots import WebotsRobotBackend
from xerxes.hal.interfaces.robot import DiscoveredDevice, RobotBackend

BackendFactory = Callable[[RobotConfigBundle], RobotBackend]


class BackendNotRegisteredError(KeyError):
    """Raised when a requested HAL backend ID is unknown."""


class BackendRegistry:
    """Registry mapping HAL backend identifiers to backend constructors."""

    def __init__(self) -> None:
        self._factories: dict[str, BackendFactory] = {}

    def register(self, backend_id: str, factory: BackendFactory) -> None:
        self._factories[backend_id] = factory

    def create(self, backend_id: str, config: RobotConfigBundle) -> RobotBackend:
        if backend_id not in self._factories:
            available = ", ".join(sorted(self._factories.keys()))
            raise BackendNotRegisteredError(
                f"Backend '{backend_id}' is not registered (available: {available})"
            )
        return self._factories[backend_id](config)

    def available_backends(self) -> list[str]:
        return sorted(self._factories.keys())


def create_default_registry() -> BackendRegistry:
    """Create the default HAL registry containing mock and reserved backends."""
    registry = BackendRegistry()
    registry.register("mock", MockRobotBackend)
    registry.register("webots", WebotsRobotBackend)
    registry.register("lsc24", Lsc24RobotBackend)
    return registry


def scan_serial_ports_passively() -> list[DiscoveredDevice]:
    """Enumerate OS serial ports without opening them or transmitting bytes."""
    devices: list[DiscoveredDevice] = []
    for port in list_ports.comports():
        devices.append(
            DiscoveredDevice(
                device_id=f"serial:{port.device}",
                kind="serial_port",
                transport="usb_serial",
                port=port.device,
                description=port.description or "Serial communication port",
                available=True,
                simulated=False,
            )
        )
    return devices


def scan_controller_devices() -> list[DiscoveredDevice]:
    return [*discover(), *scan_serial_ports_passively()]
