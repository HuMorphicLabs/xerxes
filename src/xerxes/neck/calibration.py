import hashlib
import json
import math
import os
import time
from pathlib import Path
from threading import RLock
from typing import Any

from .models import AXES, Action, Fit, Point, Record, State


def digest(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


class Calibration:
    def __init__(self, root: Path):
        self.root = root / "neck"
        self.lock = RLock()
        self.last = 0.0
        self.active = False
        self.record = Record()
        self.path = self.root / "draft.json"
        if self.path.exists():
            try:
                self.record = Record.model_validate_json(self.path.read_bytes())
                if self.record.state in (State.HARDWARE_VERIFIED, State.CALIBRATING):
                    self.record.state = State.INTERRUPTED
            except (ValueError, OSError):
                self.record.state = State.FAULT

    def write(self, path: Path, r: Record) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf8") as f:
            f.write(r.model_dump_json(indent=2))
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)

    def versions(self) -> list[int]:
        return sorted(int(x.stem) for x in self.root.glob("*.json") if x.stem.isdigit())

    def check(self, config: str) -> None:
        if self.record.config_hash and self.record.config_hash != config:
            self.active = False
            self.record.state = State.INVALIDATED
            self.write(self.path, self.record)

    def apply(self, op: str, a: Action, config: str) -> Record:
        with self.lock:
            self.check(config)
            r = self.record.model_copy(deep=True)
            axis = a.axis
            if op in ("abort", "invalidate"):
                self.active = False
                r.state = State.INTERRUPTED if op == "abort" else State.INVALIDATED
            elif op in ("import", "restore"):
                if not a.confirm:
                    raise ValueError("Confirm replacing draft")
                if op == "restore" and a.revision in self.versions():
                    r = Record.model_validate_json((self.root / f"{a.revision}.json").read_bytes())
                elif op == "import" and a.record:
                    r = a.record.model_copy(deep=True)
                else:
                    raise ValueError("Missing calibration version")
                self.active = False
                r.state = State.INVALIDATED
            elif op == "start":
                if not a.confirm or not a.unloaded or not a.assembly:
                    raise ValueError("Confirm unloaded servos and assembly ID")
                h = a.hardware or {}
                if set(h) != set(AXES) or len({v.channel for v in h.values()}) != 3:
                    raise ValueError("Three unique channels required")
                r = Record(
                    hardware=h,
                    positions={k: v.neutral for k, v in h.items()},
                    samples={k: [] for k in AXES},
                    assembly=a.assembly,
                    config_hash=config,
                    state=State.HARDWARE_VERIFIED,
                )
                self.active = True
            elif op == "geometry" and a.geometry:
                r.geometry = a.geometry
                if r.neutral:
                    r.state = State.NEUTRAL_ESTABLISHED
            elif not self.active or r.state in (State.INVALIDATED, State.FAULT):
                raise ValueError("Start a verified unloaded calibration session")
            elif op in ("sample", "jog", "fit"):
                if not axis:
                    raise ValueError("Select actuator")
                if r.neutral:
                    raise ValueError("Restart unloaded calibration before changing measurements")
                h1 = r.hardware[axis]
                points = r.samples[axis]
                if op == "jog":
                    if not a.confirm or not a.delta or time.monotonic() - self.last < 0.25:
                        raise ValueError("Confirm one nonzero step every 250 ms or slower")
                    target = r.positions[axis] + a.delta
                    if not h1.low <= target <= h1.high:
                        raise ValueError("Outside configured limits")
                    self.last = time.monotonic()
                    r.positions[axis] = target
                elif op == "sample":
                    if (
                        a.command is None
                        or a.measured_deg is None
                        or not h1.low <= a.command <= h1.high
                    ):
                        raise ValueError("Supply an in-range command and independent measurement")
                    if any(p.command == a.command for p in points):
                        raise ValueError("Duplicate command")
                    points.append(
                        Point(
                            command=a.command,
                            angle_rad=math.radians(a.measured_deg),
                            source=a.source,
                        )
                    )
                    r.fits.pop(axis, None)
                else:
                    if not {h1.low, h1.neutral, h1.high} <= {p.command for p in points}:
                        raise ValueError("Measure low, neutral and high before fitting")
                    r.fits[axis] = Fit(
                        knots=sorted((p.command, p.angle_rad) for p in points), method=a.method
                    )
                r.state = State.ACTUATORS_CALIBRATED if len(r.fits) == 3 else State.CALIBRATING
            elif op == "neutral" and a.neutral and len(r.fits) == 3:
                r.neutral = a.neutral
                r.state = State.NEUTRAL_ESTABLISHED
            elif op in ("validate", "save"):
                if not r.neutral or len(r.fits) != 3:
                    raise ValueError("Calibrate all actuators and confirm mechanical neutral")
                for k, fit in r.fits.items():
                    for p in r.samples[k]:
                        if abs(fit.convert(p.angle_rad, True) - p.command) > 1e-6:
                            raise ValueError("Calibration round trip failed")
                if op == "save":
                    if not a.confirm:
                        raise ValueError("Confirm saving a new revision")
                    r.revision = max(self.versions(), default=0) + 1
            else:
                raise ValueError("Invalid operation or missing prerequisite")
            data = r.model_dump(mode="json")
            r.geometry_hash = digest(data["geometry"])
            r.hardware_hash = digest([config, data["hardware"], r.assembly, data["neutral"]])
            if op == "save":
                self.write(self.root / f"{r.revision}.json", r)
            self.write(self.path, r)
            self.record = r
            return r
