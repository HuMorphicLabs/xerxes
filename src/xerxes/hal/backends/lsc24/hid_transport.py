"""USB HID transport for the Hiwonder 64-byte unnumbered report interface."""

import ctypes
import sys
from hashlib import sha256

import hid

from xerxes.hal.interfaces.robot import DiscoveredDevice

VID, PID = 0x0483, 0x5750
SIZE = 64


def interfaces() -> dict[str, bytes]:
    return {
        "hid:" + sha256(d["path"]).hexdigest()[:16]: d["path"]
        for d in hid.enumerate(VID, PID)
        if d["vendor_id"] == VID
        and d["product_id"] == PID
        and d.get("usage_page") in (0, 0x8C)
        and d.get("product_string") == "Hiwonder"
    }


def windows_usb_problem() -> int | None:
    """Read only present USB nodes, excluding cached unplugged devices."""
    if sys.platform != "win32":
        return None
    cm = ctypes.WinDLL("cfgmgr32")
    count = ctypes.c_ulong()
    flags = 0x101  # CM_GETIDLIST_FILTER_ENUMERATOR | CM_GETIDLIST_FILTER_PRESENT
    if cm.CM_Get_Device_ID_List_SizeW(ctypes.byref(count), "USB", flags):
        return None
    ids = ctypes.create_unicode_buffer(count.value)
    if cm.CM_Get_Device_ID_ListW("USB", ids, count, flags):
        return None
    for key in "".join(ids[:]).split("\0"):
        if not key.upper().startswith("USB\\VID_0483&PID_5750\\"):
            continue
        node, status, code = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_ulong()
        if cm.CM_Locate_DevNodeW(ctypes.byref(node), key, 0):
            continue
        if not cm.CM_Get_DevNode_Status(ctypes.byref(status), ctypes.byref(code), node, 0):
            return code.value
    return None


def discover() -> list[DiscoveredDevice]:
    devices = [
        DiscoveredDevice(
            device_id=key,
            kind="hid",
            transport="usb_hid",
            port=key,
            description="Hiwonder USB HID 0483:5750",
            available=True,
            simulated=False,
        )
        for key in interfaces()
    ]
    if devices:
        return devices
    code = windows_usb_problem()
    if code is None:
        return []
    reason = f"Windows Code {code}" if code else "HID interface unavailable"
    if code == 10:
        reason += " · USB device failed to start"
    return [
        DiscoveredDevice(
            device_id="usb:0483:5750",
            kind="usb_problem",
            transport="usb_hid",
            description=f"LSC USB 0483:5750 detected · {reason}",
            available=False,
        )
    ]


class HidPort:
    def __init__(self, key: str) -> None:
        path = interfaces().get(key)
        if not path:
            raise OSError("Hiwonder HID device is no longer available")
        self.device = hid.device()
        self.device.open_path(path)
        try:
            descriptor = bytes(self.device.get_report_descriptor())
            if (
                bytes.fromhex("75 08 95 40") not in descriptor
                or 0x85 in descriptor
                or bytes.fromhex("91 02") not in descriptor
            ):
                raise OSError("Unexpected Hiwonder HID output report layout")
        except BaseException:
            self.close()
            raise

    def write(self, frame: bytes) -> int:
        if len(frame) > SIZE:
            raise ValueError("USB HID supports up to 19 servo targets per frame")
        report = bytes(1) + frame.ljust(SIZE, bytes(1))
        # The zero report ID is a host prefix for this unnumbered interface.
        # Accept payload-only or prefix-inclusive counts. Never repeat a move.
        written = self.device.write(report)
        if written not in (SIZE, len(report)):
            detail = self.device.error() if written < 0 else None
            raise OSError(
                f"HID write returned {written}, expected 64 or 65 bytes. "
                + (detail or "Check the USB connection.")
            )
        return len(frame)

    def close(self) -> None:
        self.device.close()
