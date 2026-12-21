"""Unit tests for configuration validation, safety supervisor, command bus, and logging."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from xerxes.configuration.loader import load_robot_config, validate_all_profiles
from xerxes.configuration.settings import OperatingProfile
from xerxes.runtime.command_bus import CommandBus, CommandEnvelope, CommandRejectedError
from xerxes.safety.states import InvalidStateTransitionError, RobotState, StopMode
from xerxes.safety.supervisor import SafetyBlockedError, SafetySupervisor
from xerxes.telemetry.logging import _redact_sensitive

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"


@pytest.mark.unit
def test_all_operating_profiles_validate_22_dof(tmp_path: Path) -> None:
    from shutil import copytree, ignore_patterns

    defaults = copytree(CONFIG_DIR, tmp_path / "config", ignore=ignore_patterns("lsc.local.json"))
    profiles = validate_all_profiles(defaults)
    assert set(profiles) == set(OperatingProfile)

    bundle = load_robot_config(defaults, OperatingProfile.MOCK)
    assert bundle.dof_total == 22
    assert len(bundle.joints) == 22
    assert bundle.calibrated is False
    assert all(j.limits_deg is None for j in bundle.joints)
    assert sorted(ch for ch in bundle.servo_mapping.values() if ch) == list(range(1, 7))
    for key, channel in bundle.servo_mapping.items():
        if channel:
            entry = bundle.calibration_entries[key]
            assert entry.neutral_pulse_us == {2: 2060, 5: 1620}.get(channel, 1500)
            assert not entry.verified
            assert entry.home_pulse_us == (2220 if channel == 5 else 1500)


@pytest.mark.unit
def test_safety_supervisor_starts_disarmed_and_blocks_uncalibrated_hardware() -> None:
    supervisor = SafetySupervisor(
        simulated=False,
        calibrated=False,
        allow_physical_hardware=True,
        require_calibration_for_hardware=True,
    )
    assert supervisor.state == RobotState.OFFLINE
    supervisor.mark_connected_and_disarmed()
    assert supervisor.state == RobotState.DISARMED
    assert supervisor.is_armed is False

    with pytest.raises(SafetyBlockedError):
        supervisor.request_arm()


@pytest.mark.unit
def test_safety_supervisor_invalid_transition_and_estop() -> None:
    supervisor = SafetySupervisor(
        simulated=True,
        calibrated=False,
        allow_physical_hardware=False,
    )
    supervisor.mark_connected_and_disarmed()
    assert supervisor.request_arm() == RobotState.ARMED
    assert supervisor.trigger_stop(StopMode.SOFTWARE_STOP) == RobotState.DISARMED

    with pytest.raises(InvalidStateTransitionError):
        supervisor.transition(RobotState.EXECUTING)

    assert supervisor.trigger_stop(StopMode.PHYSICAL_EMERGENCY_STOP, reason="E-stop pressed") == (
        RobotState.FAULT
    )


@pytest.mark.unit
def test_command_bus_ownership_and_stale_rejection() -> None:
    bus = CommandBus(stale_max_age_ms=250)
    now_ms = int(time.time() * 1000)

    bus.validate_command(
        CommandEnvelope(
            owner_id="studio-1", sequence=1, sent_timestamp_ms=now_ms, command="heartbeat"
        )
    )
    assert bus.active_owner == "studio-1"

    with pytest.raises(CommandRejectedError):
        bus.validate_command(
            CommandEnvelope(
                owner_id="cli-2", sequence=1, sent_timestamp_ms=now_ms, command="heartbeat"
            )
        )

    with pytest.raises(CommandRejectedError):
        bus.validate_command(
            CommandEnvelope(
                owner_id="studio-1",
                sequence=2,
                sent_timestamp_ms=now_ms - 5000,
                command="heartbeat",
            )
        )


@pytest.mark.unit
def test_logging_redacts_sensitive_fields() -> None:
    payload = _redact_sensitive(
        None,
        "info",
        {
            "event": "auth",
            "control_token": "secret123",
            "authorization": "Bearer xyz",
            "port": 8000,
        },
    )
    assert payload["control_token"] == "[REDACTED]"
    assert payload["authorization"] == "[REDACTED]"
    assert payload["port"] == 8000
    assert "secret123" not in json.dumps(payload)
