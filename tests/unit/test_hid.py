from unittest.mock import MagicMock

import pytest

from xerxes.hal.backends.lsc24 import hid_transport as transport


def test_hid(monkeypatch: pytest.MonkeyPatch) -> None:
    device = MagicMock()
    device.get_report_descriptor.return_value = bytes.fromhex("750895409102")
    device.write.return_value = 65
    enum = MagicMock(
        return_value=[
            {
                "path": b"test",
                "product_string": "Hiwonder",
                "vendor_id": 1155,
                "product_id": 22352,
                "usage_page": 140,
            }
        ]
    )
    monkeypatch.setattr(transport.hid, "enumerate", enum)
    monkeypatch.setattr(transport.hid, "device", lambda: device)
    key = transport.discover()[0].port
    assert key
    port = transport.HidPort(key)
    enum.assert_called_with(0x0483, 0x5750)
    device.write.assert_not_called()
    frame = bytes.fromhex("5555080301e80307dc05")
    assert port.write(frame) == len(frame)
    device.write.assert_called_once_with(bytes(1) + frame + bytes(54))
    device.write.return_value = 64
    assert port.write(frame) == len(frame)
    for count in (-1, 0, 63, 66):
        device.write.return_value = count
        device.error.return_value = "Device unavailable"
        with pytest.raises(OSError, match=f"returned {count},"):
            port.write(frame)
    assert device.write.call_count == 6
    with pytest.raises(ValueError):
        port.write(bytes(65))
    port.close()
    device.close.assert_called_once()


def test_windows_start_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(transport, "interfaces", lambda: {})
    monkeypatch.setattr(transport, "windows_usb_problem", lambda: 10)
    (failed,) = transport.discover()
    assert not failed.available and failed.port is None
    assert "Code 10" in failed.description
    monkeypatch.setattr(transport, "windows_usb_problem", lambda: None)
    assert transport.discover() == []
