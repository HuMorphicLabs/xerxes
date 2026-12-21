"""Configuration models and environment settings for Xerxes."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class OperatingProfile(StrEnum):
    """Supported Xerxes operating profiles."""

    MOCK = "mock"
    WEBOTS = "webots"
    DESKTOP = "desktop"
    RASPBERRY_PI = "raspberry_pi"
    REMOTE = "remote"


class JointConfig(BaseModel):
    """Static definition of a single robot joint loaded from `config/joints.yaml`."""

    name: str
    group: str
    index: int = Field(ge=0, le=21)
    axis: str
    direction: int | None = None
    limits_deg: tuple[float, float] | None = None
    calibrated: bool = False


class JointCalibrationEntry(BaseModel):
    """Calibration metadata for a single servo channel."""

    official_id: str | None = None
    angles_deg: tuple[float, float, float] | None = None
    directions: tuple[str, str, str] | None = None
    # Signed servo degrees per degree of logical (pitch, roll).
    mix: tuple[float, float] | None = None
    neutral_pulse_us: int | None = None
    min_pulse_us: int | None = None
    max_pulse_us: int | None = None
    home_pulse_us: int | None = Field(default=None, ge=500, le=2500)
    offset_deg: float | None = None
    verified: bool = False


class ProfileConfig(BaseModel):
    """Profile-level runtime and HAL selection settings."""

    schema_version: str = "1.0.0"
    serial: dict[str, str | int | None] = {}
    profile: OperatingProfile
    description: str = ""
    hal_backend: str
    simulated: bool = False
    allow_physical_hardware: bool = False
    telemetry_rate_hz: int = Field(default=25, ge=1, le=200)
    diagnostics_rate_hz: int = Field(default=1, ge=1, le=10)


class RobotConfigBundle(BaseModel):
    """Validated collection of all Xerxes YAML configuration files."""

    robot_name: str
    robot_model: str
    dof_total: int
    joints: list[JointConfig]
    calibrated: bool
    mapping_verified: bool = False
    servo_mapping: dict[str, int | None]
    calibration_entries: dict[str, JointCalibrationEntry]
    profile_config: ProfileConfig
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    protocol_version: str = "1.0.0"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    command_watchdog_timeout_ms: int = 500
    stale_command_max_age_ms: int = 250
    require_calibration_for_hardware: bool = True


def default_repo_root() -> Path:
    """Resolve the repository root relative to this package or current working directory."""
    cwd_config = Path.cwd() / "config" / "robot.yaml"
    if cwd_config.exists():
        return Path.cwd()
    pkg_root = Path(__file__).resolve().parents[3]
    if (pkg_root / "config" / "robot.yaml").exists():
        return pkg_root
    return Path.cwd()


class XerxesSettings(BaseSettings):
    """Environment-backed runtime settings for Xerxes."""

    model_config = SettingsConfigDict(
        env_prefix="XERXES_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    profile: OperatingProfile = OperatingProfile.DESKTOP
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"
    log_format: str = "console"
    remote_url: str = "http://127.0.0.1:8000"
    control_token: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    config_dir: Path | None = None
    runtime_dir: Path | None = None

    def resolved_config_dir(self) -> Path:
        """Return the configuration directory path."""
        if self.config_dir is not None:
            return self.config_dir
        return default_repo_root() / "config"

    def resolved_runtime_dir(self) -> Path:
        """Return the runtime data directory path."""
        if self.runtime_dir is not None:
            return self.runtime_dir
        return default_repo_root() / "runtime"

    def parsed_cors_origins(self) -> list[str]:
        """Split comma-separated CORS origins into a clean list."""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]
