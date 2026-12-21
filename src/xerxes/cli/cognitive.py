import os
from urllib.parse import urlencode
from uuid import UUID

import httpx
import typer


def send(path: str, method: str = "GET", body: dict[str, object] | None = None) -> None:
    token = os.getenv("XERXES_ADMIN_TOKEN") or os.getenv("XERXES_VIEWER_TOKEN") or ""
    root = os.getenv("XERXES_RUNTIME_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        response = httpx.request(
            method,
            root + "/api/v1/" + path,
            json=body,
            headers={"Authorization": "Bearer " + token},
            timeout=10,
            trust_env=False,
        )
    except httpx.HTTPError as exc:
        raise typer.BadParameter("Runtime unavailable") from exc
    typer.echo(response.text)
    if not response.is_success:
        raise typer.Exit(1)


def register(app: typer.Typer) -> None:
    groups = {k: typer.Typer() for k in ("cognition", "odin", "echo", "vesper", "kratos", "eblis")}

    def endpoint(group: typer.Typer, name: str, path: str) -> None:
        @group.command(name)
        def get() -> None:
            send(path)

    for name, group in groups.items():
        app.add_typer(group, name=name)
        endpoint(group, "status", name + "/status")
    for name, key in (
        ("cognition", "services"),
        ("kratos", "skills"),
        ("eblis", "tools"),
        ("eblis", "tasks"),
    ):
        endpoint(groups[name], key, name + "/" + key)
    db = typer.Typer()
    groups["odin"].add_typer(db, name="db")
    endpoint(db, "status", "odin/database/health")
    endpoint(db, "list", "odin/persons")

    @db.command()
    def search(name: str) -> None:
        send("odin/persons?" + urlencode({"q": name}))

    @db.command()
    def add() -> None:
        send("odin/persons", "POST", {"full_name": typer.prompt("Full name")})

    @db.command()
    def edit(person_id: UUID) -> None:
        send("odin/persons/" + str(person_id), "PATCH", {"full_name": typer.prompt("Full name")})

    @db.command()
    def delete(person_id: UUID) -> None:
        if typer.confirm("Permanently delete person and all samples?"):
            send(f"odin/persons/{person_id}?confirm=true", "DELETE")

    @groups["echo"].command("test")
    def hearing() -> None:
        send("echo/test", "POST", {"text": "Simulated transcript"})

    def command(name: str, action: str) -> None:
        @groups[name].command(action)
        def run(text: str) -> None:
            send(name + "/" + action, "POST", {"text": text})

    command("vesper", "test")
    command("kratos", "preview")
    command("eblis", "command")
