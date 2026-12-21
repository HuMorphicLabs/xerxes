"""YAML configuration loader and validator for Xerxes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from xerxes.configuration.settings import (
    JointCalibrationEntry,
    JointConfig,
    OperatingProfile,
    ProfileConfig,
    RobotConfigBundle,
)


class ConfigValidationError(ValueError):
    """Raised when Xerxes YAML configuration fails structural or safety validation."""


def _load_yaml_dict(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigValidationError(f"Missing required configuration file: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ConfigValidationError(f"Expected YAML mapping in {path}")
    return data


def load_robot_config(
    config_dir: Path,
    profile: OperatingProfile = OperatingProfile.MOCK,
) -> RobotConfigBundle:
    """Load and validate all Xerxes YAML configs for the selected profile."""
    robot_raw = _load_yaml_dict(config_dir / "robot.yaml")
    joints_raw = _load_yaml_dict(config_dir / "joints.yaml")
    cal_raw = _load_yaml_dict(config_dir / "calibration.yaml")
    mapping_raw = _load_yaml_dict(config_dir / "servo_mapping.yaml")
    safety_raw = _load_yaml_dict(config_dir / "safety.yaml")
    network_raw = _load_yaml_dict(config_dir / "network.yaml")
    profile_raw = _load_yaml_dict(config_dir / "profiles" / f"{profile.value}.yaml")

    robot_section = robot_raw.get("robot", {})
    dof_total = int(robot_section.get("dof_total", 0))
    if dof_total != 22:
        raise ConfigValidationError(f"Expected 22 DOF in robot.yaml, got {dof_total}")

    joints_list_raw = joints_raw.get("joints", [])
    if not isinstance(joints_list_raw, list) or len(joints_list_raw) != dof_total:
        raise ConfigValidationError(
            f"joints.yaml must define exactly {dof_total} joints, found {len(joints_list_raw)}"
        )

    joints = [JointConfig.model_validate(item) for item in joints_list_raw]
    names = [j.name for j in joints]
    indices = [j.index for j in joints]
    if len(set(names)) != dof_total:
        raise ConfigValidationError("Duplicate joint names detected in joints.yaml")
    if set(indices) != set(range(dof_total)):
        raise ConfigValidationError("Joint indices in joints.yaml must cover 0..21 uniquely")

    raw_mapping = mapping_raw.get("mapping", {})
    if not isinstance(raw_mapping, dict):
        raise ConfigValidationError("servo_mapping.yaml 'mapping' must be a mapping")
    actuators = [name for name in names if name not in ("neck_pitch", "neck_roll")] + [
        "neck_left",
        "neck_right",
    ]
    servo_mapping: dict[str, int | None] = {}
    for joint_name in actuators:
        if joint_name not in raw_mapping:
            raise ConfigValidationError(f"Joint '{joint_name}' missing from servo_mapping.yaml")
        val = raw_mapping[joint_name]
        if val is not None and (type(val) is not int or not 1 <= val <= 24):
            raise ConfigValidationError(f"Invalid LSC ID for {joint_name}")
        servo_mapping[joint_name] = val

    raw_cal_joints = cal_raw.get("joints", {})
    if not isinstance(raw_cal_joints, dict):
        raise ConfigValidationError("calibration.yaml 'joints' must be a mapping")
    calibration_entries: dict[str, JointCalibrationEntry] = {}
    for joint_name in actuators:
        if joint_name not in raw_cal_joints:
            raise ConfigValidationError(f"Joint '{joint_name}' missing from calibration.yaml")
        calibration_entries[joint_name] = JointCalibrationEntry.model_validate(
            raw_cal_joints[joint_name]
        )

    profile_config = ProfileConfig.model_validate(profile_raw)
    safety_section = safety_raw.get("safety", {})
    api_section = network_raw.get("api", {})
    cors_section = network_raw.get("cors", {})

    bundle = RobotConfigBundle(
        robot_name=str(robot_section.get("name", "Xerxes")),
        robot_model=str(robot_section.get("model", "xerxes-humanoid-22dof")),
        dof_total=dof_total,
        joints=joints,
        calibrated=bool(cal_raw.get("calibrated", False)),
        mapping_verified=mapping_raw.get("verified") is True,
        servo_mapping=servo_mapping,
        calibration_entries=calibration_entries,
        profile_config=profile_config,
        api_host=str(api_section.get("host", "127.0.0.1")),
        api_port=int(api_section.get("port", 8000)),
        protocol_version=str(api_section.get("protocol_version", "1.0.0")),
        cors_origins=list(
            cors_section.get("allowed_origins", ["http://localhost:5173", "http://127.0.0.1:5173"])
        ),
        command_watchdog_timeout_ms=int(safety_section.get("command_watchdog_timeout_ms", 500)),
        stale_command_max_age_ms=int(safety_section.get("stale_command_max_age_ms", 250)),
        require_calibration_for_hardware=bool(
            safety_section.get("require_calibration_for_hardware", True)
        ),
    )

    local = config_dir / "lsc.local.json"
    if local.exists():
        from xerxes.configuration.bench import Bench

        Bench.model_validate_json(local.read_bytes()).apply(bundle)
    return bundle


def validate_all_profiles(config_dir: Path) -> list[OperatingProfile]:
    """Validate every operating profile YAML against the core config files."""
    validated: list[OperatingProfile] = []
    for profile in OperatingProfile:
        load_robot_config(config_dir=config_dir, profile=profile)
        validated.append(profile)
    return validated
