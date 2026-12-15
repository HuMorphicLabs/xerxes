"""Robot-relative neck commands and absolute workbook servo angles."""

from math import isfinite

from xerxes.configuration.settings import RobotConfigBundle

PAIR = ("neck_left", "neck_right")


def resolve(config: RobotConfigBundle, targets: dict[str, float]) -> dict[str, float]:
    result = targets.copy()
    if not result or set(result).intersection(PAIR):
        raise ValueError("Select logical joints. Neck actuators must move together.")
    if {"neck_pitch", "neck_roll"}.intersection(result):
        if not {"neck_pitch", "neck_roll"}.issubset(result):
            raise ValueError("Supply both pitch and roll")
        pitch = result.pop("neck_pitch")
        roll = result.pop("neck_roll")
        left, right = (config.calibration_entries[n].mix for n in PAIR)
        if not left or not right or abs(left[0] * right[1] - left[1] * right[0]) < 1e-8:
            raise ValueError("Differential neck requires two independent calibrated mix rows")
        for name, row in zip(PAIR, (left, right), strict=True):
            angles = config.calibration_entries[name].angles_deg
            if not angles:
                raise ValueError("Missing neck servo limits")
            result[name] = angles[1] + row[0] * pitch + row[1] * roll
    for name, angle in result.items():
        entry = config.calibration_entries.get(name)
        limits = entry.angles_deg if entry else None
        if not limits or not isfinite(angle) or not limits[0] <= angle <= limits[2]:
            raise ValueError(f"{name}: missing calibration or target outside travel")
    return result
