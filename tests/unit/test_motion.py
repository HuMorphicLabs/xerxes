import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xerxes.api.server import create_app
from xerxes.configuration.loader import load_robot_config
from xerxes.hal.backends.lsc24.backend import Lsc24RobotBackend
from xerxes.motion.poses import resolve


def test_differential_and_packet() -> None:
    config = load_robot_config(Path("config"))
    targets = {"neck_pitch": 10.0, "neck_roll": 5.0}
    with pytest.raises(ValueError):
        resolve(config, targets)
    for name, sign in (("neck_left", 1), ("neck_right", -1)):
        entry = config.calibration_entries[name]
        entry.mix = (1, sign)
        entry.angles_deg = (60, 90, 120)
    assert resolve(config, targets) == {"neck_left": 105, "neck_right": 95}
    with pytest.raises(ValueError):
        resolve(config, {"neck_pitch": 25, "neck_roll": 10})
    backend = Lsc24RobotBackend(config)
    with pytest.raises(ValueError):
        backend.packet({"neck_yaw": 92}, 1000)
    config.servo_mapping["neck_yaw"] = 1
    entry = config.calibration_entries["neck_yaw"]
    entry.verified = True
    entry.min_pulse_us, entry.neutral_pulse_us, entry.max_pulse_us = 600, 1500, 2400
    assert backend.packet({"neck_yaw": 92}, 1000) == bytes.fromhex("55 55 08 03 01 e8 03 01 dc 05")


def test_mock_motion() -> None:
    from xerxes.configuration.settings import OperatingProfile, XerxesSettings

    with TestClient(create_app(XerxesSettings(profile=OperatingProfile.MOCK))) as client:
        entries = client.get("/api/v1/motion").json()["entries"]
        pose = {k: v["angles_deg"][1] for k, v in entries.items() if v["angles_deg"]}
        assert len(pose) == 20 and pose["neck_yaw"] == 92

        def play(seq: int) -> int:
            return client.post(
                "/api/v1/motion",
                json={
                    "command": "play",
                    "owner_id": "test",
                    "sequence": seq,
                    "sent_timestamp_ms": int(time.time() * 1000),
                    "frames": [{"duration_ms": 100, "targets": pose}],
                },
            ).status_code

        assert play(1) == 409
        assert client.post("/api/v1/safety/arm").status_code == 200
        assert play(2) == 200
        pose["left_hip_pitch"] = 166
        assert play(3) == 409


def test_saved_channels_and_servo_test(tmp_path: Path) -> None:
    from shutil import copytree

    from xerxes.configuration.settings import XerxesSettings

    directory = tmp_path / "config"
    copytree("config", directory)
    (directory / "lsc.local.json").unlink(missing_ok=True)
    settings = XerxesSettings(
        config_dir=directory, runtime_dir=tmp_path / "runtime", profile="mock"
    )
    with TestClient(create_app(settings)) as client:
        url = "/api/v1/motion"
        rows = {name: {} for name in client.get(url).json()["entries"]}
        rows["neck_yaw"] = {
            "channel": 1,
            "min_pulse_us": 600,
            "neutral_pulse_us": 1500,
            "max_pulse_us": 2300,
            "verified": True,
        }
        assert client.put(url + "/calibration", json={"rows": rows}).status_code == 200
        rows["left_hip_pitch"] = {"channel": 1}
        assert client.put(url + "/calibration", json={"rows": rows}).status_code == 409
        rows["left_hip_pitch"] = {"min_pulse_us": 1800, "neutral_pulse_us": 1500}
        assert client.put(url + "/calibration", json={"rows": rows}).status_code == 422

        def test_pulse(value: int, seq: int) -> int:
            return client.post(
                url + "/test",
                json={
                    "actuator": "neck_yaw",
                    "pulse": value,
                    "owner_id": "bench",
                    "sequence": seq,
                    "command": "test",
                    "sent_timestamp_ms": int(time.time() * 1000),
                },
            ).status_code

        assert test_pulse(1500, 1) == 409
        assert client.post("/api/v1/safety/arm").status_code == 200
        assert test_pulse(2400, 2) == 409
        assert test_pulse(1500, 3) == 200
        assert client.put(url + "/calibration", json={"rows": {}}).status_code == 409
    loaded = load_robot_config(directory)
    assert loaded.servo_mapping["neck_yaw"] == 1
    assert not loaded.calibrated


def test_physical_bench_isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from shutil import copytree
    from unittest.mock import MagicMock

    import yaml

    from xerxes.configuration.settings import OperatingProfile, XerxesSettings

    directory = tmp_path / "config"
    copytree("config", directory)
    (directory / "lsc.local.json").unlink(missing_ok=True)
    profile = directory / "profiles/desktop.yaml"
    settings = yaml.safe_load(profile.read_text())
    settings["allow_physical_hardware"] = True
    settings["serial"]["port"] = "FAKE"
    profile.write_text(yaml.safe_dump(settings))
    serial = MagicMock()
    serial.write.side_effect = len
    port = MagicMock(device="FAKE", description="Bench adapter")
    monkeypatch.setattr("xerxes.hal.registry.list_ports.comports", lambda: [port])
    monkeypatch.setattr("xerxes.hal.backends.lsc24.backend.serial.Serial", lambda *a, **kw: serial)
    app = create_app(
        XerxesSettings(
            config_dir=directory, runtime_dir=tmp_path / "runtime", profile=OperatingProfile.DESKTOP
        )
    )
    with TestClient(app) as client:
        connection = "/api/v1/connection"
        assert client.get(connection).json()["state"] == "OFFLINE"
        assert client.put(connection, json={"port": "FAKE"}).json()["connected"]
        serial.write.assert_not_called()
        url = "/api/v1/motion"
        row = {"channel": 7, "min_pulse_us": 1100, "neutral_pulse_us": 1500, "max_pulse_us": 1900}

        def attempt(seq: int, pulse: int, name: str = "neck_yaw") -> int:
            return client.post(
                url + "/bench",
                json={
                    "actuator": name,
                    "pulse": pulse,
                    "row": row,
                    "physical": True,
                    "command": "test-one-channel",
                    "sent_timestamp_ms": int(time.time() * 1000),
                    "owner_id": "bench",
                    "sequence": seq,
                },
            ).status_code

        serial.write.assert_not_called()
        assert attempt(1, 1950) == 409
        assert attempt(2, 1500) == 200
        serial.write.assert_called_once_with(bytes.fromhex("55 55 08 03 01 e8 03 07 dc 05"))
        assert (
            client.put(url + "/calibration/neck_yaw", json={**row, "verified": True}).status_code
            == 200
        )
        assert attempt(3, 1500, "left_hip_pitch") == 409
        assert client.post("/api/v1/safety/arm").status_code == 403
        assert serial.write.call_count == 1
        arm = "/api/v1/safety/arm-selected"
        assert client.post(arm, json={"right_shoulder_pitch": 1}).status_code == 409
        assert client.post(arm, json={"neck_yaw": 8}).status_code == 409
        assert client.post(arm, json={"neck_yaw": 7}).status_code == 200
        assert serial.write.call_count == 1

        def play_selected(seq: int, last: dict[str, float]) -> int:
            return client.post(
                url,
                json={
                    "command": "play",
                    "physical": True,
                    "owner_id": "bench",
                    "playback_id": "follow-test",
                    "sequence": seq,
                    "sent_timestamp_ms": int(time.time() * 1000),
                    "frames": [
                        {"targets": {"neck_yaw": 92}, "duration_ms": 100},
                        {"targets": last, "duration_ms": 100},
                    ],
                },
            ).status_code

        assert play_selected(4, {"left_shoulder_pitch": 135}) == 409
        assert serial.write.call_count == 1
        with client.websocket_connect("/ws/telemetry") as ws:
            assert ws.receive_json()["playback"] is None
            assert play_selected(5, {}) == 200
            packets_seen = [ws.receive_json() for _ in range(5)]
            progress = [p["playback"] for p in packets_seen if p.get("playback")]
            assert progress and progress[0]["id"] == "follow-test"
            assert 0 <= progress[0]["ms"] < 100
            assert app.state.orchestrator.latest_telemetry_packet()["playback"] is None
        assert serial.write.call_count == 2
        assert serial.write.call_args.args[0] == bytes.fromhex("55 55 08 03 01 64 00 07 dc 05")
        assert client.post("/api/v1/safety/disarm").status_code == 200
        assert client.get(connection).json()["selected"] == []
        row["channel"] = 8
        assert client.put(url + "/calibration/left_hip_pitch", json=row).status_code == 200
    loaded = load_robot_config(directory)
    assert loaded.servo_mapping["neck_yaw"] == 7
    assert loaded.servo_mapping["left_hip_pitch"] == 8
    assert loaded.calibration_entries["neck_yaw"].verified
    assert not loaded.calibrated

    # Exercise the full hardware route using only temporary fixture calibration.
    with TestClient(
        create_app(XerxesSettings(config_dir=directory, runtime_dir=tmp_path / "runtime"))
    ) as client:
        assert client.put(connection, json={"port": "FAKE"}).json()["connected"]
        entries = client.get(url).json()["entries"]
        rows = {name: {**row, "channel": i, "verified": True} for i, name in enumerate(entries, 1)}
        assert client.put(url + "/calibration", json={"rows": rows}).status_code == 200
        assert client.post("/api/v1/safety/arm").status_code == 200
        serial.write.reset_mock()
        payload = {
            "command": "play",
            "physical": True,
            "owner_id": "exercise",
            "frames": [
                {"targets": {"left_shoulder_pitch": a}, "duration_ms": 100} for a in [135, 145, 135]
            ],
            "sent_timestamp_ms": int(time.time() * 1000),
            "sequence": 1,
        }
        result = client.post(url, json=payload)
        assert result.status_code == 200, result.text
        assert serial.write.call_count == 3
        packets = [call.args[0] for call in serial.write.call_args_list]
        assert packets[0] == packets[2] != packets[1]
        assert packets[0][-3] == rows["left_shoulder_pitch"]["channel"]
        assert client.post("/api/v1/safety/disarm").status_code == 200


def test_dashboard_serial_switch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from shutil import copytree
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from xerxes.configuration.settings import OperatingProfile, XerxesSettings

    directory = tmp_path / "config"
    copytree("config", directory)
    profile = directory / "profiles/desktop.yaml"
    original = profile.read_bytes()
    serial = MagicMock()
    port = SimpleNamespace(device="COM17", description="USB serial")
    monkeypatch.setattr("xerxes.hal.registry.list_ports.comports", lambda: [port])
    factory = MagicMock(return_value=serial)
    monkeypatch.setattr("xerxes.hal.backends.lsc24.backend.serial.Serial", factory)
    app = create_app(
        XerxesSettings(
            config_dir=directory,
            runtime_dir=tmp_path / "runtime",
            profile=OperatingProfile.MOCK,
            control_token="unit",
        )
    )
    with TestClient(app) as client:
        url = "/api/v1/connection"
        payload = {"port": "COM17"}
        assert client.put(url, json=payload).status_code == 401
        client.headers.update({"Authorization": "Bearer unit"})
        assert client.put(url, json={"port": "COM99"}).status_code == 409
        assert client.post("/api/v1/safety/arm").status_code == 200
        assert client.put(url, json=payload).status_code == 409
        factory.assert_not_called()
        client.post("/api/v1/safety/disarm")
        factory.side_effect = OSError("Port busy")
        assert client.put(url, json=payload).status_code == 409
        assert client.get(url).json()["backend"] == "mock"
        factory.side_effect = None
        link = client.put(url, json=payload).json()
        assert link["connected"] and link["state"] == "DISARMED"
        assert client.get("/api/v1/status").json()["profile"] == "desktop"
        assert client.get("/api/v1/motion").json()["simulated"] is False
        serial.write.assert_not_called()
        link = client.put(url, json={"port": None}).json()
        assert link["backend"] == "lsc24" and not link["connected"]
        assert link["state"] == "OFFLINE"
        serial.close.assert_called_once()
        assert client.get("/api/v1/status").json()["profile"] == "desktop"
        assert client.put(url, json=payload).json()["connected"]
        assert profile.read_bytes() == original
