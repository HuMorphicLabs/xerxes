"""Reserved CLI command placeholders for future phases."""

from __future__ import annotations

import typer

from xerxes.cli.output import fail_unavailable


def register_reserved_commands(app: typer.Typer) -> None:
    """Register reserved commands that explicitly report Phase 1 unavailability."""
    reserved: list[tuple[str, str]] = [
        ("joints", "Joint inspection and commanding will arrive in Phase 2."),
        ("motion", "Pose and motion playback commands will arrive in Phase 2."),
        ("calibrate", "Guided servo calibration will arrive with the LSC-24CH hardware phase."),
        ("sensors", "IMU and sensor streaming commands are reserved for Raspberry Pi integration."),
        ("simulation", "Webots simulation bridge commands will arrive after Webots asset sync."),
        ("diagnostics", "Extended CLI diagnostics commands will expand in Phase 2."),
        (
            "service",
            "Systemd service management commands apply to Linux/Raspberry Pi deployment.",
        ),
        ("arm", "CLI arming is reserved until interactive safety confirmation is implemented."),
        (
            "disarm",
            "CLI disarming is reserved until interactive safety confirmation is implemented.",
        ),
        ("stop", "Use Studio or POST /api/v1/safety/stop in Phase 1; CLI stop is reserved."),
    ]

    for name, note in reserved:

        def _make_cmd(cmd_name: str, cmd_note: str) -> None:
            @app.command(name=cmd_name, help=f"[Reserved] {cmd_note}")
            def _reserved() -> None:
                fail_unavailable(f"xerxes {cmd_name}", cmd_note)
                raise typer.Exit(code=2)

        _make_cmd(name, note)
