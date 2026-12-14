"""Hardware Abstraction Layer (HAL) package."""

from xerxes.hal.capabilities import BackendCapabilities
from xerxes.hal.registry import (
    BackendNotRegisteredError,
    BackendRegistry,
    create_default_registry,
    scan_serial_ports_passively,
)

__all__ = [
    "BackendCapabilities",
    "BackendNotRegisteredError",
    "BackendRegistry",
    "create_default_registry",
    "scan_serial_ports_passively",
]
