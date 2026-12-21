import json
from pathlib import Path

import typer

from .cognitive import send

neck = typer.Typer()
calibrate = typer.Typer()
geometry = typer.Typer()
neck.add_typer(calibrate, name="calibrate")
neck.add_typer(geometry, name="geometry")


@neck.command()
@calibrate.command()
def status() -> None:
    send("neck/status")


@geometry.command()
def show() -> None:
    send("neck/geometry")


@geometry.command()
def validate(path: Path) -> None:
    from xerxes.neck.models import Geometry

    typer.echo(Geometry.model_validate_json(path.read_bytes()).model_dump_json())


def bind(operation: str) -> None:
    @calibrate.command(operation)
    def invoke(file: Path | None = None) -> None:
        send("neck/calibration/" + operation, "POST", json.loads(file.read_text()) if file else {})


for name in (
    "start",
    "jog",
    "sample",
    "fit",
    "neutral",
    "validate",
    "save",
    "abort",
    "invalidate",
    "restore",
    "import",
    "geometry",
):
    bind(name)


@calibrate.command()
def actuator(name: str) -> None:
    if name not in ("neck_left", "neck_right", "neck_yaw"):
        raise typer.BadParameter("Unknown actuator")
    send("neck/actuator/" + name)


@neck.command()
def ik(
    pitch: float = typer.Option(...),
    roll: float = typer.Option(...),
    yaw: float = typer.Option(...),
) -> None:
    send("neck/kinematics/inverse", "POST", {"degrees": [pitch, roll, yaw]})


@neck.command()
def fk(
    left: float = typer.Option(...),
    right: float = typer.Option(...),
    yaw: float = typer.Option(...),
) -> None:
    send("neck/kinematics/forward", "POST", {"degrees": [left, right, yaw]})
