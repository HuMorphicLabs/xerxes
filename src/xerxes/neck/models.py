from datetime import UTC, datetime
from enum import StrEnum
from math import isfinite
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Axis = Literal["neck_left", "neck_right", "neck_yaw"]
AXES = ("neck_left", "neck_right", "neck_yaw")
Vec = tuple[float, float, float]


class State(StrEnum):
    UNCALIBRATED = "UNCALIBRATED"
    HARDWARE_VERIFIED = "HARDWARE_VERIFIED"
    CALIBRATING = "CALIBRATING"
    ACTUATORS_CALIBRATED = "ACTUATORS_CALIBRATED"
    NEUTRAL_ESTABLISHED = "NEUTRAL_ESTABLISHED"
    GEOMETRY_VERIFIED = "GEOMETRY_VERIFIED"
    KINEMATICS_VALIDATED = "KINEMATICS_VALIDATED"
    WORKSPACE_VALIDATED = "WORKSPACE_VALIDATED"
    READY = "READY"
    INTERRUPTED = "INTERRUPTED"
    INVALIDATED = "INVALIDATED"
    FAULT = "FAULT"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Link(Model):
    servo_origin: Vec | None = None
    servo_axis: Vec | None = None
    horn_radius: float | None = Field(default=None, gt=0)
    horn_u: Vec | None = None
    horn_v: Vec | None = None
    rod_length: float | None = Field(default=None, gt=0)
    attachment: Vec | None = None
    branch: Literal[-1, 1] | None = None
    joint_type: str | None = None
    articulation_limits: tuple[float, float] | None = None


class Geometry(Model):
    schema_version: Literal[1] = 1
    geometry_verified: Literal[False] = False
    units: Literal["metre,radian"] = "metre,radian"
    rotation_order: str | None = None
    pivot_type: str | None = None
    pivot: Vec | None = None
    pivot_axes: tuple[Vec, Vec] | None = None
    left: Link = Field(default_factory=Link)
    right: Link = Field(default_factory=Link)
    yaw_origin: Vec | None = None
    yaw_axis: Vec | None = None
    head_transform: tuple[Vec, Vec, Vec, Vec] | None = None
    mass_kg: float | None = Field(default=None, gt=0)
    centre_of_mass: Vec | None = None


class Hardware(Model):
    channel: int = Field(ge=1, le=24, strict=True)
    model: str = Field(min_length=1)
    unit: Literal["us"] = "us"
    low: int = Field(gt=0, strict=True)
    neutral: int = Field(gt=0, strict=True)
    high: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if not self.low < self.neutral < self.high:
            raise ValueError("Supply ordered limits and neutral")
        return self


class Point(Model):
    command: int = Field(strict=True)
    angle_rad: float
    source: Literal["manual", "simulated", "webots", "inclinometer", "optical", "imu", "adc"]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Fit(Model):
    knots: list[tuple[int, float]] = Field(min_length=3)
    method: Literal["linear", "piecewise"] = "piecewise"
    backlash_rad: float | None = Field(default=None, ge=0)
    repeatability_rad: float | None = Field(default=None, ge=0)
    velocity_rad_s: float | None = Field(default=None, gt=0)
    acceleration_rad_s2: float | None = Field(default=None, gt=0)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def monotone(self) -> Self:
        sign = self.direction
        for (u, a), (v, b) in zip(self.knots, self.knots[1:], strict=False):
            if v <= u or sign * (b - a) <= 0:
                raise ValueError("Duplicate or nonmonotonic calibration samples")
        if self.method == "linear":
            start, end = self.knots[0], self.knots[-1]
            for x, y in self.knots:
                if (
                    abs(y - start[1] - (x - start[0]) * (end[1] - start[1]) / (end[0] - start[0]))
                    > 1e-7
                ):
                    raise ValueError("Measured curve requires piecewise mapping")
        return self

    @property
    def direction(self) -> int:
        return 1 if self.knots[-1][1] > self.knots[0][1] else -1

    def convert(self, value: float, inverse: bool = False) -> float:
        for (x, y), (z, w) in zip(self.knots, self.knots[1:], strict=False):
            if inverse:
                if isfinite(value) and min(y, w) <= value <= max(y, w):
                    return x + (value - y) * (z - x) / (w - y)
                continue
            if isfinite(value) and min(x, z) <= value <= max(x, z):
                return y + (value - x) * (w - y) / (z - x)
        raise ValueError("Outside measured range")


class Neutral(Model):
    horn_offsets_rad: Vec
    pitch_roll_yaw_rad: Vec
    branch: str = Field(min_length=1)
    frame: str = Field(min_length=1)
    aligned_without_preload: Literal[True]


class Record(Model):
    schema_version: Literal[1] = 1
    state: State = State.UNCALIBRATED
    hardware: dict[str, Hardware] = {}
    samples: dict[str, list[Point]] = {}
    fits: dict[str, Fit] = {}
    neutral: Neutral | None = None
    geometry: Geometry = Field(default_factory=Geometry)
    config_hash: str = ""
    geometry_hash: str = ""
    hardware_hash: str = ""
    positions: dict[str, int] = {}
    assembly: str = ""
    revision: int = 0


class Action(Model):
    confirm: bool = False
    unloaded: bool = False
    hardware: dict[str, Hardware] | None = None
    assembly: str = ""
    axis: Axis | None = None
    command: int | None = Field(default=None, strict=True)
    delta: int | None = Field(default=None, ge=-5, le=5, strict=True)
    measured_deg: float | None = None
    source: Literal["manual", "simulated"] = "manual"
    method: Literal["linear", "piecewise"] = "piecewise"
    neutral: Neutral | None = None
    geometry: Geometry | None = None
    revision: int | None = None
    record: Record | None = None
