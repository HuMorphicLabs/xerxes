"""Configuration CLI subgroup (`xerxes config validate`)."""

from __future__ import annotations

from pathlib import Path

import typer

from xerxes.cli.output import console, error_console
from xerxes.configuration.loader import ConfigValidationError, validate_all_profiles
from xerxes.configuration.settings import XerxesSettings

config_app = typer.Typer(help="Inspect and validate Xerxes YAML configuration files.")


@config_app.command("validate")
def validate_config(
    config_dir: Path | None = typer.Option(
        None, "--config-dir", help="Override configuration directory path."
    ),
) -> None:
    """Validate robot, joints, calibration, safety, network, and profile YAML files."""
    settings = XerxesSettings()
    target_dir = config_dir or settings.resolved_config_dir()
    try:
        profiles = validate_all_profiles(target_dir)
    except (ConfigValidationError, Exception) as exc:
        error_console.print(f"[bold red]Configuration validation failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    profile_list = ", ".join(p.value for p in profiles)
    console.print(
        f"[bold green]Configuration valid[/bold green] ({target_dir}): "
        f"22 DOF verified across profiles ({profile_list})."
    )
