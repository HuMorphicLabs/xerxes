"""Xerxes CLI main entrypoint (`xerxes`)."""

from __future__ import annotations

import asyncio
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

import httpx
import typer
import uvicorn
import websockets
from rich.panel import Panel
from rich.table import Table

from xerxes import PROTOCOL_VERSION, __version__
from xerxes.api.server import create_app
from xerxes.cli.cognitive import register
from xerxes.cli.commands.config_cmd import config_app
from xerxes.cli.commands.reserved import register_reserved_commands
from xerxes.cli.neck import neck
from xerxes.cli.output import console, error_console, fetch_json, render_kv_table
from xerxes.configuration.loader import ConfigValidationError, validate_all_profiles
from xerxes.configuration.settings import OperatingProfile, XerxesSettings, default_repo_root
from xerxes.hal.registry import scan_serial_ports_passively

app = typer.Typer(
    name="xerxes",
    help="Xerxes 22-DOF Humanoid Robot Control, Simulation & Diagnostics CLI.",
    no_args_is_help=True,
)
app.add_typer(config_app, name="config")
app.add_typer(neck, name="neck")
register(app)
register_reserved_commands(app)


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"xerxes {__version__} (protocol {PROTOCOL_VERSION})")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show Xerxes version and protocol version.",
    ),
) -> None:
    """Xerxes robotics CLI."""


@app.command()
def doctor() -> None:
    """Inspect environment, dependencies, configuration, and Webots availability."""
    settings = XerxesSettings()
    config_dir = settings.resolved_config_dir()
    runtime_dir = settings.resolved_runtime_dir()

    table = Table(title="Xerxes Environment Doctor")
    table.add_column("Check", style="bold cyan")
    table.add_column("Status", style="bold")
    table.add_column("Details")

    table.add_row(
        "OS / Arch",
        "OK",
        f"{platform.system()} {platform.release()} ({platform.machine()})",
    )
    table.add_row("Python", "OK", platform.python_version())

    for tool in ("uv", "node", "pnpm", "git"):
        path = shutil.which(tool)
        table.add_row(tool, "OK" if path else "MISSING", path or "Not in PATH")

    webots_exe = shutil.which("webots") or (
        r"C:\Program Files\Webots\msys64\mingw64\bin\webots.exe"
        if Path(r"C:\Program Files\Webots\msys64\mingw64\bin\webots.exe").exists()
        else None
    )
    table.add_row(
        "Webots",
        "OK" if webots_exe else "NOT FOUND",
        webots_exe or "Optional for mock profile",
    )

    try:
        profiles = validate_all_profiles(config_dir)
        table.add_row("Config YAML", "OK", f"22 DOF valid ({len(profiles)} profiles)")
    except ConfigValidationError as exc:
        table.add_row("Config YAML", "FAIL", str(exc))

    runtime_ok = runtime_dir.exists()
    table.add_row("Runtime Dir", "OK" if runtime_ok else "MISSING", str(runtime_dir))

    ports = scan_serial_ports_passively()
    table.add_row("Serial Ports (passive)", "INFO", f"{len(ports)} detected")

    console.print(table)


@app.command()
def devices(
    remote: str | None = typer.Option(
        None, "--remote", help="Query a running Xerxes backend URL instead of local passive scan."
    ),
) -> None:
    """List available HAL devices and serial ports without transmitting commands."""
    if remote:
        try:
            payload = fetch_json(remote, "/api/v1/devices")
        except httpx.HTTPError as exc:
            error_console.print(f"[red]Failed to query {remote}:[/red] {exc}")
            raise typer.Exit(code=1) from exc
        dev_list = payload.get("devices", [])
    else:
        dev_list = [d.model_dump() for d in scan_serial_ports_passively()]

    table = Table(title="Discovered Devices (Passive)")
    table.add_column("ID", style="cyan")
    table.add_column("Kind")
    table.add_column("Transport")
    table.add_column("Port")
    table.add_column("Simulated")
    table.add_column("Description")

    for dev in dev_list:
        table.add_row(
            str(dev.get("device_id", "")),
            str(dev.get("kind", "")),
            str(dev.get("transport", "")),
            str(dev.get("port") or "-"),
            "yes" if dev.get("simulated") else "no",
            str(dev.get("description", "")),
        )
    if not dev_list:
        console.print("No physical serial devices detected (mock runtime runs in-memory).")
    else:
        console.print(table)


@app.command()
def status(
    remote: str | None = typer.Option(
        None, "--remote", help="Backend runtime base URL (defaults to XERXES_REMOTE_URL)."
    ),
) -> None:
    """Query status from the running local or remote Xerxes backend runtime."""
    settings = XerxesSettings()
    base_url = remote or settings.remote_url
    try:
        data = fetch_json(base_url, "/api/v1/status")
    except httpx.HTTPError as exc:
        error_console.print(
            f"[red]Cannot reach Xerxes runtime at {base_url}:[/red] {exc}\n"
            "Start the backend first with: [bold]xerxes start --profile desktop[/bold]"
        )
        raise typer.Exit(code=1) from exc

    rows = [
        ("Robot", f"{data.get('robot_name')} ({data.get('robot_model')})"),
        ("Profile", str(data.get("profile"))),
        ("Backend", str(data.get("backend"))),
        ("State", str(data.get("robot_state"))),
        ("Armed", str(data.get("armed"))),
        ("Simulated", str(data.get("simulated"))),
        ("Calibrated", str(data.get("calibrated"))),
        ("Physical Hardware", "ALLOWED" if data.get("physical_hardware_allowed") else "DISABLED"),
        ("DOF", str(data.get("dof_total"))),
        ("Uptime", f"{data.get('uptime_s')} s"),
    ]
    console.print(Panel(render_kv_table("Xerxes Runtime Status", rows), border_style="cyan"))


@app.command()
def start(
    profile: OperatingProfile = typer.Option(
        OperatingProfile.DESKTOP, "--profile", "-p", help="Operating profile."
    ),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host."),
    port: int = typer.Option(8000, "--port", help="Bind port."),
    log_level: str = typer.Option("INFO", "--log-level", help="Logging verbosity."),
    log_format: str = typer.Option("console", "--log-format", help="console or json."),
) -> None:
    """Start the Xerxes backend runtime server."""
    if profile not in {OperatingProfile.MOCK, OperatingProfile.DESKTOP}:
        console.print(
            f"[yellow]Warning:[/yellow] Profile '{profile.value}' has hardware/bridge execution "
            "disabled in Phase 1; runtime will start in safe fault/unavailable mode."
        )

    settings = XerxesSettings(
        profile=profile,
        host=host,
        port=port,
        log_level=log_level,
        log_format=log_format,
    )
    fastapi_app = create_app(settings)
    console.print(
        f"[bold cyan]Starting Xerxes runtime[/bold cyan] profile={profile.value} "
        f"on http://{host}:{port}"
    )
    uvicorn.run(fastapi_app, host=host, port=port, log_level=log_level.lower())


@app.command()
def studio(
    port: int = typer.Option(5173, "--port", help="Vite dev server port."),
    launch: bool = typer.Option(
        True, "--launch/--no-launch", help="Launch pnpm dev server for Xerxes Studio."
    ),
) -> None:
    """Start or inspect Xerxes Studio frontend."""
    repo_root = default_repo_root()
    studio_dir = repo_root / "apps" / "studio"
    if not studio_dir.exists():
        error_console.print(f"[red]Xerxes Studio directory not found:[/red] {studio_dir}")
        raise typer.Exit(code=1)

    if not launch:
        console.print(f"Xerxes Studio path: {studio_dir}\nRun: pnpm --filter xerxes-studio dev")
        return

    pnpm_bin = shutil.which("pnpm")
    if not pnpm_bin:
        error_console.print("[red]pnpm not found in PATH.[/red]")
        raise typer.Exit(code=1)

    console.print(f"[cyan]Starting Xerxes Studio on http://localhost:{port}[/cyan]")
    env = os.environ.copy()
    subprocess.run(
        [pnpm_bin, "--filter", "xerxes-studio", "dev", "--port", str(port)],
        cwd=str(repo_root),
        env=env,
        check=False,
    )


@app.command()
def logs(
    follow: bool = typer.Option(False, "--follow", "-f", help="Stream live logs via /ws/logs."),
    remote: str | None = typer.Option(None, "--remote", help="Remote runtime URL for --follow."),
    lines: int = typer.Option(25, "--lines", "-n", help="Number of recent local log lines."),
) -> None:
    """View recent structured logs or stream live logs from the backend runtime."""
    settings = XerxesSettings()
    if follow:
        base = (remote or settings.remote_url).rstrip("/")
        ws_base = base.replace("https://", "wss://").replace("http://", "ws://")
        ws_url = f"{ws_base}/ws/logs"

        async def _stream() -> None:
            async with websockets.connect(ws_url) as socket:
                async for message in socket:
                    if isinstance(message, bytes):
                        console.print(message.decode("utf-8", errors="replace"))
                    else:
                        parsed = json.loads(message)
                        if parsed.get("type") == "heartbeat":
                            continue
                        console.print(
                            f"[dim]{parsed.get('timestamp_utc', '')}[/dim] "
                            f"[bold]{parsed.get('level', '')}[/bold] "
                            f"{parsed.get('logger', '')}: {parsed.get('event', '')}"
                        )

        try:
            asyncio.run(_stream())
        except KeyboardInterrupt:
            return
        except Exception as exc:
            error_console.print(f"[red]WebSocket log stream failed ({ws_url}):[/red] {exc}")
            raise typer.Exit(code=1) from exc
        return

    log_file = settings.resolved_runtime_dir() / "logs" / "xerxes.log.jsonl"
    if not log_file.exists():
        console.print(f"No log file yet at {log_file}")
        return
    all_lines = log_file.read_text(encoding="utf-8").splitlines()
    for line in all_lines[-lines:]:
        console.print(line)
