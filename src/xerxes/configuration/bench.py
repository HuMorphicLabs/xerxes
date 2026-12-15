"""One atomic overlay keeps LSC wiring and PWM anchors together."""

from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

from pydantic import BaseModel, Field, StrictBool, model_validator

from xerxes.configuration.settings import RobotConfigBundle

Pulse = Annotated[int, Field(strict=True, ge=500, le=2500)]


class Wiring(BaseModel):
    channel: int | None = Field(default=None, strict=True, ge=1, le=24)
    min_pulse_us: Pulse | None = None
    neutral_pulse_us: Pulse | None = None
    max_pulse_us: Pulse | None = None
    verified: StrictBool = False

    @model_validator(mode="after")
    def validate_row(self) -> "Wiring":
        pulses = [self.min_pulse_us, self.neutral_pulse_us, self.max_pulse_us]
        values = [v for v in pulses if v is not None]
        if values != sorted(set(values)):
            raise ValueError("PWM must increase from minimum to neutral to maximum")
        if self.verified and (self.channel is None or len(values) != 3):
            raise ValueError("Verified rows need a channel and all three pulses")
        return self


class Bench(BaseModel):
    rows: dict[str, Wiring]

    def apply(self, config: RobotConfigBundle) -> None:
        if self.rows.keys() != config.calibration_entries.keys():
            raise ValueError("Expected exactly the configured actuators")
        ids = [row.channel for row in self.rows.values() if row.channel is not None]
        if len(ids) != len(set(ids)):
            raise ValueError("Each LSC channel must be unique")
        for name, row in self.rows.items():
            for joint in config.joints:
                if joint.name == name:
                    joint.calibrated = row.verified
            config.servo_mapping[name] = row.channel
            config.calibration_entries[name] = config.calibration_entries[name].model_copy(
                update=row.model_dump(exclude={"channel"})
            )
        config.mapping_verified = all(row.verified for row in self.rows.values())
        config.calibrated = config.mapping_verified

    def save(self, directory: Path) -> None:
        with NamedTemporaryFile(dir=directory, delete=False, mode="w", encoding="utf-8") as out:
            temporary = Path(out.name)
            out.write(self.model_dump_json(indent=2))
        try:
            temporary.replace(directory / "lsc.local.json")
        finally:
            temporary.unlink(missing_ok=True)
