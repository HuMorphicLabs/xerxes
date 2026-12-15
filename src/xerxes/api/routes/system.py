"""REST API v1 system, discovery, joints, and diagnostics routes."""

from __future__ import annotations

import platform

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from xerxes import PROTOCOL_VERSION, __version__
from xerxes.api.dependencies import get_orchestrator, verify_control_token
from xerxes.api.schemas import (
    CapabilitiesResponse,
    DeviceDiscoveryResponse,
    DiagnosticsResponse,
    HealthResponse,
    JointsResponse,
    StatusResponse,
    VersionResponse,
)
from xerxes.hal.interfaces.actuator import JointStateSnapshot
from xerxes.hal.interfaces.imu import ImuSample
from xerxes.runtime.orchestrator import RuntimeOrchestrator

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> HealthResponse:
    """Liveness and basic state probe."""
    return HealthResponse(
        version=__version__,
        protocol_version=PROTOCOL_VERSION,
        robot_state=orchestrator.robot_state,
        simulated=orchestrator.capabilities.simulated,
    )


@router.get("/api/v1/version", response_model=VersionResponse, tags=["system"])
async def version() -> VersionResponse:
    """Return runtime and protocol version information."""
    return VersionResponse(
        version=__version__,
        protocol_version=PROTOCOL_VERSION,
        python_version=platform.python_version(),
        platform=platform.platform(),
    )


@router.get("/api/v1/status", response_model=StatusResponse, tags=["system"])
async def status(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> StatusResponse:
    """Return consolidated robot runtime, safety, and profile status."""
    safety = orchestrator.safety_snapshot()
    return StatusResponse(
        robot_name=orchestrator.config.robot_name,
        robot_model=orchestrator.config.robot_model,
        profile=orchestrator.settings.profile.value,
        backend=orchestrator.capabilities.backend_id,
        robot_state=safety.state,
        armed=safety.armed,
        simulated=orchestrator.capabilities.simulated,
        calibrated=safety.calibrated,
        physical_hardware_allowed=safety.physical_hardware_allowed,
        fault_reason=safety.fault_reason,
        last_stop_mode=safety.last_stop_mode,
        active_control_owner=orchestrator.command_bus.active_owner,
        uptime_s=orchestrator.uptime_s,
        dof_total=orchestrator.config.dof_total,
    )


@router.get("/api/v1/devices", response_model=DeviceDiscoveryResponse, tags=["hardware"])
async def devices(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> DeviceDiscoveryResponse:
    """Passively enumerate virtual backends and host serial ports."""
    discovered = await orchestrator.discover_devices()
    return DeviceDiscoveryResponse(
        profile=orchestrator.settings.profile.value,
        devices=discovered,
    )


@router.get("/api/v1/capabilities", response_model=CapabilitiesResponse, tags=["hardware"])
async def capabilities(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> CapabilitiesResponse:
    """Return explicit HAL capability flags."""
    return CapabilitiesResponse(capabilities=orchestrator.capabilities)


@router.get("/api/v1/joints", response_model=JointsResponse, tags=["motion"])
async def joints(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> JointsResponse:
    """Return 22-DOF joint metadata and latest telemetry values."""
    packet = orchestrator.latest_telemetry_packet()
    if packet is not None:
        joint_items = [JointStateSnapshot.model_validate(item) for item in packet["joints"]]
        imu_item = ImuSample.model_validate(packet["imu"])
    else:
        joint_items = [
            JointStateSnapshot(
                name=j.name,
                group=j.group,
                index=j.index,
                axis=j.axis,
                commanded_deg=None,
                measured_deg=None,
                estimated_deg=None,
                feedback_available=False,
                calibrated=j.calibrated,
                limits_deg=j.limits_deg,
                servo_channel=orchestrator.config.servo_mapping.get(j.name),
                simulated=orchestrator.capabilities.simulated,
            )
            for j in orchestrator.config.joints
        ]
        imu_item = ImuSample(available=False, simulated=orchestrator.capabilities.simulated)

    return JointsResponse(
        simulated=orchestrator.capabilities.simulated,
        robot_state=orchestrator.robot_state,
        calibrated=orchestrator.config.calibrated,
        imu=imu_item,
        joints=joint_items,
    )


@router.get("/api/v1/diagnostics", response_model=DiagnosticsResponse, tags=["system"])
async def diagnostics(
    orchestrator: RuntimeOrchestrator = Depends(get_orchestrator),
) -> DiagnosticsResponse:
    """Return latest host and runtime resource diagnostics."""
    return DiagnosticsResponse(diagnostics=orchestrator.latest_diagnostics())


class ConnectionChoice(BaseModel):
    port: str | None = Field(min_length=1, max_length=256)


@router.get("/api/v1/connection", tags=["hardware"])
async def connection(runtime: RuntimeOrchestrator = Depends(get_orchestrator)) -> dict[str, object]:
    return runtime.connection()


@router.put("/api/v1/connection", tags=["hardware"], dependencies=[Depends(verify_control_token)])
async def switch(
    choice: ConnectionChoice, runtime: RuntimeOrchestrator = Depends(get_orchestrator)
) -> dict[str, object]:
    try:
        await runtime.switch_connection(choice.port)
    except (ValueError, OSError, NotImplementedError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return runtime.connection()
