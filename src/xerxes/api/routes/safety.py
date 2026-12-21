"""REST API v1 safety routes (arm, disarm, stop)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from xerxes.api.dependencies import get_orchestrator, verify_control_token
from xerxes.api.schemas import SafetyActionResponse, SafetyStopRequest
from xerxes.runtime.orchestrator import RuntimeOrchestrator
from xerxes.safety.states import InvalidStateTransitionError
from xerxes.safety.supervisor import SafetyBlockedError

router = APIRouter(prefix="/api/v1/safety", tags=["safety"])


@router.post(
    "/arm",
    response_model=SafetyActionResponse,
    dependencies=[Depends(verify_control_token)],
)
async def arm_robot(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> SafetyActionResponse:
    """Explicitly arm the robot if safety and calibration gates permit."""
    try:
        new_state = await orchestrator.arm()
    except SafetyBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except NotImplementedError as exc:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc)) from exc

    return SafetyActionResponse(
        robot_state=new_state,
        armed=orchestrator.safety_snapshot().armed,
        message="Robot armed",
    )


@router.post(
    "/disarm",
    response_model=SafetyActionResponse,
    dependencies=[Depends(verify_control_token)],
)
async def disarm_robot(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> SafetyActionResponse:
    """Transition robot safely to DISARMED."""
    try:
        new_state = await orchestrator.disarm()
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return SafetyActionResponse(
        robot_state=new_state,
        armed=orchestrator.safety_snapshot().armed,
        message="Robot disarmed",
    )


@router.post(
    "/stop",
    response_model=SafetyActionResponse,
    dependencies=[Depends(verify_control_token)],
)
async def stop_robot(
    payload: SafetyStopRequest,
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> SafetyActionResponse:
    """Trigger a software, controlled, power-isolation, or E-stop transition."""
    new_state = await orchestrator.trigger_stop(payload.mode, reason=payload.reason)
    return SafetyActionResponse(
        robot_state=new_state,
        armed=orchestrator.safety_snapshot().armed,
        message=f"Stop executed ({payload.mode.value})",
    )


@router.post("/arm-selected", dependencies=[Depends(verify_control_token)])
async def arm_selected(
    selected: dict[str, int], orchestrator: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    """Explicit scoped arming. Only saved, verified channels can be armed."""
    try:
        await orchestrator.arm_selected(selected)
    except (SafetyBlockedError, InvalidStateTransitionError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return orchestrator.connection()
