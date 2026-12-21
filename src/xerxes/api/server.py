"""FastAPI application factory and lifespan management."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from xerxes import __version__
from xerxes.api.routes import motion, safety, system, ws
from xerxes.api.routes.cognition import router as cognition
from xerxes.api.routes.neck import router as neck
from xerxes.cognition.supervisor import Supervisor
from xerxes.configuration.settings import XerxesSettings
from xerxes.neck.calibration import Calibration
from xerxes.runtime.orchestrator import RuntimeOrchestrator
from xerxes.telemetry.logging import configure_logging


def create_app(settings: XerxesSettings | None = None) -> FastAPI:
    """Create and configure the Xerxes FastAPI application."""
    resolved_settings = settings or XerxesSettings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logging_runtime = configure_logging(
            level=resolved_settings.log_level,
            log_format=resolved_settings.log_format,
            log_dir=resolved_settings.resolved_runtime_dir() / "logs",
            enable_file=True,
        )
        orchestrator = RuntimeOrchestrator(
            resolved_settings,
            log_buffer=logging_runtime.stream_buffer,
        )
        app.state.orchestrator = orchestrator
        app.state.neck = Calibration(resolved_settings.resolved_runtime_dir())
        app.state.logging_runtime = logging_runtime
        await orchestrator.start()
        app.state.cognition = Supervisor(orchestrator)
        await app.state.cognition.setup()
        try:
            yield
        finally:
            await app.state.cognition.close()
            await orchestrator.stop_runtime()
            logging_runtime.shutdown()

    app = FastAPI(
        title="Xerxes Runtime API",
        version=__version__,
        description="Backend runtime API and WebSocket transport for Xerxes 22-DOF humanoid.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.parsed_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(cognition)
    app.include_router(neck)
    app.include_router(motion.router)
    app.include_router(system.router)
    app.include_router(safety.router)
    app.include_router(ws.router)
    return app
