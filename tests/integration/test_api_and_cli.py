"""Integration tests for FastAPI REST/WebSocket runtime and Xerxes CLI."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from xerxes.api.server import create_app
from xerxes.cli.main import app as cli_app
from xerxes.configuration.settings import OperatingProfile, XerxesSettings

REPO_ROOT = Path(__file__).resolve().parents[2]


def _mock_settings(tmp_path: Path) -> XerxesSettings:
    return XerxesSettings(
        profile=OperatingProfile.MOCK,
        config_dir=REPO_ROOT / "config",
        runtime_dir=tmp_path / "runtime",
    )


@pytest.mark.integration
def test_rest_and_websocket_mock_runtime(tmp_path: Path) -> None:
    fastapi_app = create_app(_mock_settings(tmp_path))
    with TestClient(fastapi_app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["robot_state"] == "DISARMED"
        assert health.json()["simulated"] is True

        status_resp = client.get("/api/v1/status")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["robot_state"] == "DISARMED"
        assert status_data["armed"] is False
        assert status_data["simulated"] is True
        assert status_data["physical_hardware_allowed"] is False
        assert status_data["dof_total"] == 22

        version_resp = client.get("/api/v1/version")
        assert version_resp.status_code == 200
        assert version_resp.json()["protocol_version"] == "1.0.0"

        caps_resp = client.get("/api/v1/capabilities")
        assert caps_resp.status_code == 200
        assert caps_resp.json()["capabilities"]["simulated"] is True
        assert caps_resp.json()["capabilities"]["supports_position_feedback"] is False

        devices_resp = client.get("/api/v1/devices")
        assert devices_resp.status_code == 200
        assert any(d["device_id"] == "mock-humanoid-22dof" for d in devices_resp.json()["devices"])

        joints_resp = client.get("/api/v1/joints")
        assert joints_resp.status_code == 200
        joints_data = joints_resp.json()
        assert len(joints_data["joints"]) == 22
        assert joints_data["simulated"] is True
        assert all(j["measured_deg"] is None for j in joints_data["joints"])
        assert all(j["feedback_available"] is False for j in joints_data["joints"])

        diag_resp = client.get("/api/v1/diagnostics")
        assert diag_resp.status_code == 200
        assert "process_rss_mb" in diag_resp.json()["diagnostics"]

        arm_resp = client.post("/api/v1/safety/arm")
        assert arm_resp.status_code == 200
        assert arm_resp.json()["robot_state"] == "ARMED"

        stop_resp = client.post(
            "/api/v1/safety/stop",
            json={"mode": "software_stop", "reason": "integration test stop"},
        )
        assert stop_resp.status_code == 200
        assert stop_resp.json()["robot_state"] == "DISARMED"

        with client.websocket_connect("/ws/telemetry") as ws:
            raw = ws.receive_text()
            frame = json.loads(raw)
            assert frame["type"] == "telemetry"
            assert frame["simulated"] is True
            assert len(frame["joints"]) == 22

        with client.websocket_connect("/ws/control") as ws:
            ws.send_text(
                json.dumps(
                    {
                        "owner_id": "test-client",
                        "sequence": 1,
                        "sent_timestamp_ms": int(time.time() * 1000),
                        "command": "heartbeat",
                    }
                )
            )
            ack = json.loads(ws.receive_text())
            assert ack["accepted"] is True


@pytest.mark.integration
def test_cli_functional_and_reserved_commands() -> None:
    runner = CliRunner()

    ver = runner.invoke(cli_app, ["--version"])
    assert ver.exit_code == 0
    assert "xerxes 0.1.0" in ver.stdout

    cfg = runner.invoke(cli_app, ["config", "validate"])
    assert cfg.exit_code == 0
    assert "22 DOF verified" in cfg.stdout

    doc = runner.invoke(cli_app, ["doctor"])
    assert doc.exit_code == 0
    assert "Xerxes Environment Doctor" in doc.stdout

    reserved = runner.invoke(cli_app, ["calibrate"])
    assert reserved.exit_code == 2
