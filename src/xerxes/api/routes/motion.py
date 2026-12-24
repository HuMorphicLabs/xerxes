"""Motion catalog, dry run and synchronized playback."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from xerxes.api.dependencies import get_orchestrator, verify_control_token
from xerxes.configuration.bench import Bench, Pulse, Wiring
from xerxes.motion.poses import resolve
from xerxes.runtime.command_bus import CommandEnvelope, CommandRejectedError
from xerxes.runtime.orchestrator import RuntimeOrchestrator

router = APIRouter(prefix="/api/v1/motion")


class Frame(BaseModel):
    targets: dict[str, FiniteFloat]
    duration_ms: int = Field(ge=100, le=30000)


class Sequence(CommandEnvelope):
    playback_id: str = Field(default="", max_length=80)
    physical: bool = False
    frames: list[Frame] = Field(min_length=1, max_length=100)


@router.get("")
def catalog(runtime: RuntimeOrchestrator = Depends(get_orchestrator)) -> dict[str, object]:
    return {
        "entries": runtime.config.calibration_entries,
        "channels": runtime.config.servo_mapping,
        "simulated": runtime.capabilities.simulated,
    }


@router.post("", dependencies=[Depends(verify_control_token)])
async def execute(
    sequence: Sequence, runtime: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    try:
        if sequence.command == "preview":
            return {"frames": [resolve(runtime.config, f.targets) for f in sequence.frames]}
        if sequence.command != "play":
            raise ValueError("Expected preview or play")
        if sequence.physical == runtime.capabilities.simulated:
            raise ValueError("Mode changed. Refresh Studio and confirm the current backend")
        runtime.command_bus.validate_command(sequence)
        await runtime.play(
            [(f.targets, f.duration_ms) for f in sequence.frames], sequence.playback_id
        )
        return {"frames_sent": len(sequence.frames)}
    except (ValueError, CommandRejectedError) as exc:
        runtime.event_bus.publish(
            category="motion.rejected", severity="warning", message=str(exc), details={}
        )
        raise HTTPException(409, str(exc)) from exc


class ServoTest(CommandEnvelope):
    expected_simulated: bool | None = None
    actuator: str
    pulse: Pulse


@router.put("/calibration", dependencies=[Depends(verify_control_token)])
async def save(
    bench: Bench, runtime: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    try:
        runtime.save_calibration(bench)
        return catalog(runtime)
    except (ValueError, OSError) as exc:
        runtime.event_bus.publish(
            category="motion.rejected", severity="warning", message=str(exc), details={}
        )
        raise HTTPException(409, str(exc)) from exc


@router.post("/test", dependencies=[Depends(verify_control_token)])
async def test_one(
    request: ServoTest, runtime: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    try:
        runtime.command_bus.validate_command(request)
        if (
            request.expected_simulated is not None
            and request.expected_simulated != runtime.capabilities.simulated
        ):
            raise ValueError("Runtime mode changed. Refresh first.")
        await runtime.test_servo(request.actuator, request.pulse)
        return {"simulated": runtime.capabilities.simulated, "pulse": request.pulse}
    except (ValueError, CommandRejectedError) as exc:
        runtime.event_bus.publish(
            category="motion.rejected", severity="warning", message=str(exc), details={}
        )
        raise HTTPException(409, str(exc)) from exc


class BenchTest(CommandEnvelope):
    actuator: str
    row: Wiring
    pulse: Pulse
    physical: bool


@router.post("/bench", dependencies=[Depends(verify_control_token)])
async def bench_test(
    request: BenchTest, runtime: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    try:
        if request.command != "test-one-channel":
            raise ValueError("Confirm a single-channel test")
        runtime.command_bus.validate_command(request)
        await runtime.bench_test(request.actuator, request.row, request.pulse, request.physical)
        return {"pulse": request.pulse, "simulated": runtime.capabilities.simulated}
    except (ValueError, CommandRejectedError) as exc:
        runtime.event_bus.publish(
            category="motion.rejected", severity="warning", message=str(exc), details={}
        )
        raise HTTPException(409, str(exc)) from exc


@router.put("/calibration/{name}", dependencies=[Depends(verify_control_token)])
async def save_one(
    name: str, row: Wiring, runtime: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    try:
        runtime.save_calibration(runtime.validate_row(name, row))
        return catalog(runtime)
    except (ValueError, OSError) as exc:
        runtime.event_bus.publish(
            category="motion.rejected", severity="warning", message=str(exc), details={}
        )
        raise HTTPException(409, str(exc)) from exc
