"""FastAPI dependencies for accessing runtime orchestrator and verifying auth."""

from __future__ import annotations

from fastapi import Header, HTTPException, Request, status

from xerxes.runtime.orchestrator import RuntimeOrchestrator


def get_orchestrator(request: Request) -> RuntimeOrchestrator:
    """Retrieve the singleton RuntimeOrchestrator attached to FastAPI app state."""
    orchestrator = getattr(request.app.state, "orchestrator", None)
    if orchestrator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Runtime orchestrator is not initialized",
        )
    if not isinstance(orchestrator, RuntimeOrchestrator):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid runtime orchestrator instance",
        )
    return orchestrator


def verify_control_token(
    request: Request,
    authorization: str | None = Header(default=None),
) -> None:
    """Enforce bearer token authentication on mutating control routes when configured."""
    orchestrator = get_orchestrator(request)
    expected = orchestrator.settings.control_token
    if not expected:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer control token",
        )
    provided = authorization.removeprefix("Bearer ").strip()
    if provided != expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid control token",
        )
