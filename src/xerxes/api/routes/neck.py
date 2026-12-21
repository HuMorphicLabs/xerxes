import math
from typing import Any

from fastapi import APIRouter, Depends, Request

from xerxes.api.routes.cognition import Protected, authorize
from xerxes.neck.calibration import Calibration, digest
from xerxes.neck.models import Action, Geometry, Record
from xerxes.neck.synthetic import Probe, transform
from xerxes.safety.states import RobotState

router = APIRouter(
    prefix="/api/v1/neck", dependencies=[Depends(authorize)], route_class=Protected, tags=["Neck"]
)


def identity(runtime: Any) -> str:
    return digest(
        [
            runtime.config.servo_mapping,
            {
                k: v.model_dump(mode="json")
                for k, v in runtime.config.calibration_entries.items()
                if k.startswith("neck_")
            },
        ]
    )


@router.get("/status")
@router.get("/calibration")
async def status(request: Request) -> dict[str, Any]:
    runtime = request.app.state.orchestrator
    engine: Calibration = request.app.state.neck
    engine.check(identity(runtime))
    return {
        "record": engine.record,
        "history": engine.versions(),
        "active": engine.active,
        "simulated": runtime.capabilities.simulated,
        "physical_motion": False,
        "safety": runtime.robot_state,
        "measured_feedback": None,
    }


@router.get("/geometry")
async def geometry(request: Request) -> Geometry:
    engine: Calibration = request.app.state.neck
    return engine.record.geometry


@router.put("/geometry")
async def geometry_update(request: Request, value: Geometry) -> Record:
    return await action(request, "geometry", Action(geometry=value))


@router.post("/calibration/{op}")
async def action(request: Request, op: str, value: Action) -> Record:
    runtime = request.app.state.orchestrator
    engine: Calibration = request.app.state.neck
    if op not in ("abort", "invalidate"):
        if not runtime.capabilities.simulated or runtime.settings.profile.value != "mock":
            raise ValueError("Use the mock profile for neck calibration")
        if runtime.robot_state != RobotState.DISARMED or runtime.motion_busy:
            raise ValueError("Disarm and wait for idle")
    record = engine.apply(op, value, identity(runtime))
    if op == "jog" and value.axis and value.axis in record.fits:
        angle = record.fits[value.axis].convert(record.positions[value.axis])
        runtime.preview_neck(value.axis, math.degrees(angle))
    runtime.event_bus.publish(
        category="neck.calibration",
        severity="info",
        message=op,
        details={"state": record.state.value, "physical": False},
    )
    return record


@router.get("/history/{revision}")
async def history(request: Request, revision: int) -> dict[str, Any]:
    engine: Calibration = request.app.state.neck
    if revision not in engine.versions():
        raise LookupError("Unknown revision")
    saved = Record.model_validate_json((engine.root / f"{revision}.json").read_bytes())
    current = engine.record.model_dump(mode="json")
    changed = [k for k, v in saved.model_dump(mode="json").items() if current[k] != v]
    return {"record": saved, "changed": changed}


@router.post("/kinematics/{direction}")
async def fixture(direction: str, probe: Probe) -> dict[str, Any]:
    if direction not in ("forward", "inverse"):
        raise ValueError("Choose forward or inverse")
    return {
        "synthetic": True,
        "physical": False,
        "degrees": transform(probe.degrees, direction == "inverse"),
    }


@router.get("/actuator/{name}")
async def actuator(request: Request, name: str) -> dict[str, Any]:
    record: Record = request.app.state.neck.record
    if name not in record.hardware:
        raise LookupError("No actuator record")
    return {
        "hardware": record.hardware[name],
        "command": record.positions.get(name),
        "samples": record.samples.get(name, []),
        "fit": record.fits.get(name),
    }
