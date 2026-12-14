"""Rich console output and HTTP/WebSocket helpers for the Xerxes CLI."""

from __future__ import annotations

from typing import Any

import httpx
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()
error_console = Console(stderr=True)


def fail_unavailable(command_name: str, phase_note: str) -> None:
    """Explicitly report that a reserved CLI command is unavailable in Phase 1."""
    error_console.print(
        Panel.fit(
            f"[bold yellow]Command '{command_name}' is not available yet.[/bold yellow]\n"
            f"{phase_note}\n"
            "Physical execution is never simulated for unimplemented commands.",
            title="Xerxes CLI — Unavailable",
            border_style="yellow",
        )
    )


def fetch_json(base_url: str, path: str, *, timeout: float = 3.0) -> dict[str, Any]:
    """Query the Xerxes backend runtime REST API cleanly without touching hardware."""
    url = f"{base_url.rstrip('/')}{path}"
    with httpx.Client(timeout=timeout) as client:
        response = client.get(url)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError(f"Expected JSON object from {url}")
        return payload


def render_kv_table(title: str, rows: list[tuple[str, str]]) -> Table:
    """Build a clean two-column Rich key-value table."""
    table = Table(title=title, show_header=False, box=None, pad_edge=False)
    table.add_column("Key", style="bold cyan", no_wrap=True)
    table.add_column("Value", style="white")
    for key, val in rows:
        table.add_row(key, val)
    return table
