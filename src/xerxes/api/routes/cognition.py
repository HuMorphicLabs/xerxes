import asyncio
import os
import secrets
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import ValidationError

from xerxes.cognition.common.schemas import Command, Tool
from xerxes.cognition.eblis.planner import ALLOWED
from xerxes.cognition.odin.database.schemas import Patch, Person
from xerxes.cognition.supervisor import Supervisor


def authorize(request: Request, response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    auth = request.headers.get("authorization", "")
    for role in ["admin", "viewer"]:
        token = os.getenv("XERXES_" + role.upper() + "_TOKEN")
        if token and secrets.compare_digest(auth.encode(), ("Bearer " + token).encode()):
            if role == "viewer" and request.method != "GET":
                raise HTTPException(403, "Admin required")
            return
    raise HTTPException(401, "Enter a configured Studio admin or viewer token")


class Protected(APIRoute):
    def get_route_handler(self) -> Any:
        original = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                result = await original(request)
                result.headers["Cache-Control"] = "no-store"
                return result
            except RequestValidationError as exc:
                raise HTTPException(422, "Invalid request fields") from exc
            except HTTPException:
                raise
            except LookupError as exc:
                if isinstance(exc, KeyError) and "XERXES_DATABASE_URL" in str(exc):
                    raise HTTPException(503, "Database URL missing") from exc
                raise HTTPException(404, "Record or service unavailable") from exc
            except (ValueError, ValidationError) as exc:
                raise HTTPException(
                    422,
                    "Check field values and consent"
                    if isinstance(exc, ValidationError)
                    else str(exc),
                ) from exc
            except ImportError as exc:
                raise HTTPException(503, "Install the required optional provider") from exc
            except Exception as exc:
                raise HTTPException(
                    503, "Provider unavailable. Check configuration, dependencies and migrations."
                ) from exc

        return handle


router = APIRouter(
    prefix="/api/v1", dependencies=[Depends(authorize)], route_class=Protected, tags=["Cognition"]
)


def supervisor(request: Request) -> Supervisor:
    value: Supervisor = request.app.state.cognition
    return value


S = Depends(supervisor)


@router.get("/cognition/status")
async def overview(s: Supervisor = S) -> dict[str, Any]:
    return {"services": s.registry.statuses(), "events": list(s.events.recent)[:30]}


@router.get("/cognition/services")
async def services(s: Supervisor = S) -> list[dict[str, Any]]:
    return s.registry.statuses()


@router.get("/cognition/services/{name}")
@router.get("/odin/status")
@router.get("/echo/status")
@router.get("/kratos/status")
@router.get("/vesper/status")
@router.get("/eblis/status")
async def status(request: Request, s: Supervisor = S) -> dict[str, Any]:
    name = request.path_params.get("name", request.url.path.split("/")[-2])
    return s.registry[name].health()


@router.post("/cognition/services/{name}/{action}")
async def control(
    name: str,
    action: Literal["start", "stop", "restart", "enable", "disable", "test", "cancel", "discover"],
    s: Supervisor = S,
) -> Any:
    if action in ("test", "cancel", "discover"):
        return await s.registry.call(Tool(subsystem=name, capability=action))
    return await s.control(name, action)


@router.get("/eblis/tools")
async def tools() -> dict[str, list[str]]:
    return ALLOWED


@router.get("/eblis/tasks")
async def tasks(s: Supervisor = S) -> list[Any]:
    return list(getattr(s.registry["eblis"], "history", []))


@router.get("/kratos/skills")
async def skills(s: Supervisor = S) -> Any:
    return await s.registry.call(Tool(subsystem="kratos", capability="skills"))


@router.post("/echo/test")
@router.post("/vesper/test")
@router.post("/eblis/command")
@router.post("/kratos/preview")
async def command(request: Request, body: Command, s: Supervisor = S) -> Any:
    name = request.url.path.split("/")[-2]
    result = await s.registry.call(
        Tool(
            subsystem=name,
            capability={"eblis": "command", "kratos": "preview"}.get(name, "test"),
            argument=body.text,
        )
    )

    if (
        name == "eblis"
        and body.person_id
        and result.get("status") == "completed"
        and s.db
        and s.db.provider == "postgresql"
    ):

        def remember() -> None:
            assert s.db
            with s.db.transaction() as conn:
                conn.execute(
                    """INSERT INTO odin_admin.conversation_memory(person_id,kind,body)
                    SELECT id,'last',%s FROM vision.persons WHERE id=%s AND consent AND active
                    ON CONFLICT(person_id,kind) DO UPDATE SET body=excluded.body""",
                    (body.text + " - " + str(result.get("response", ""))[:4000], body.person_id),
                )

        await asyncio.to_thread(remember)
    return result


@router.post("/odin/camera/{action}")
async def camera(
    action: Literal["start", "stop", "frame", "tracks"],
    index: int = Query(0, ge=0, le=2),
    s: Supervisor = S,
) -> Any:
    result = await s.registry.call(
        Tool(
            subsystem="odin",
            capability="frame" if action == "frame" else "camera_" + action,
            argument=str(index),
        )
    )
    return Response(result, media_type="image/jpeg") if action == "frame" else result


async def db(s: Supervisor, op: str, key: str = "", **kwargs: Any) -> Any:
    if not s.db or not s.registry["odin"].config.enabled:
        raise HTTPException(503, "Database disabled")
    result = await asyncio.to_thread(s.db.run, op, key, **kwargs)
    if op in (
        "create",
        "edit",
        "upload",
        "replace",
        "rebuild",
        "regenerate",
        "persons",
        "samples",
        "embeddings",
    ):
        s.events.emit("odin", "odin.database.updated", operation=op)
    return result


@router.get("/odin/database/health")
async def health(s: Supervisor = S) -> dict[str, Any]:
    info = {
        "provider": s.db.provider if s.db else "disabled",
        "encoder": bool(s.db and s.db.encoder),
        "model": s.db.encoder.model if s.db and s.db.encoder else None,
        "warning": s.problem,
    }
    try:
        await db(s, "stats")
    except Exception:
        return {**info, "connected": False}
    return {**info, "connected": True}


@router.get("/odin/database/stats")
async def stats(s: Supervisor = S) -> Any:
    return await db(s, "stats")


@router.get("/odin/audit")
async def audit(s: Supervisor = S) -> Any:
    return await db(s, "audit")


@router.get("/odin/objects")
async def objects(s: Supervisor = S) -> Any:
    return await db(s, "objects")


@router.get("/odin/persons")
async def people(
    q: str = Query("", max_length=200),
    active: bool | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    s: Supervisor = S,
) -> Any:
    return await db(s, "list", q=q, active=active, page=page, size=size)


@router.post("/odin/persons", status_code=201)
async def add(person: Person, s: Supervisor = S) -> Any:
    return await db(s, "create", values=person.model_dump())


@router.get("/odin/persons/{key}")
async def person(key: str, s: Supervisor = S) -> Any:
    return await db(s, "get", key)


@router.patch("/odin/persons/{key}")
async def edit(key: str, patch: Patch, s: Supervisor = S) -> Any:
    return await db(s, "edit", key, values=patch.model_dump(exclude_unset=True))


@router.get("/odin/persons/{key}/embeddings")
async def inventory(key: str, s: Supervisor = S) -> Any:
    return await db(s, "inventory", key)


@router.get("/odin/persons/{key}/samples")
async def gallery(key: str, s: Supervisor = S) -> Any:
    return await db(s, "gallery", key)


@router.post("/odin/persons/{key}/samples", status_code=201)
async def upload(key: str, request: Request, s: Supervisor = S) -> Any:
    return await db(s, "upload", key, raw=await photo_body(request))


@router.post("/odin/search")
async def search_photo(request: Request, s: Supervisor = S) -> Any:
    if os.getenv("XERXES_ODIN_ARCFACE") == "1":
        from xerxes.cognition.odin.database.arc import search

        if not s.db or not s.registry["odin"].config.enabled or s.db.mem:
            raise HTTPException(503, "ArcFace database disabled")
        return await asyncio.to_thread(search, s.db, await photo_body(request))
    return await db(s, "match", raw=await photo_body(request))


@router.put("/odin/samples/{key}")
async def replace_photo(key: str, request: Request, s: Supervisor = S) -> Any:
    return await db(s, "replace", key, raw=await photo_body(request))


@router.post("/odin/persons/{key}/regenerate")
async def rebuild(key: str, s: Supervisor = S) -> Any:
    return await db(s, "rebuild", key)


async def photo_body(request: Request) -> bytes:
    if request.headers.get("content-type") not in ("image/jpeg", "image/png"):
        raise HTTPException(415, "JPEG or PNG required")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 5242880:
            raise HTTPException(413, "Maximum 5 MiB")
        raw.extend(chunk)
    return bytes(raw)


@router.get("/odin/samples/{key}")
async def image(key: str, s: Supervisor = S) -> Response:
    return Response(await db(s, "image", key), media_type="image/jpeg")


@router.post("/odin/samples/{key}/regenerate")
async def regenerate(key: str, s: Supervisor = S) -> Any:
    return await db(s, "regenerate", key)


@router.delete("/odin/{table}/{key}")
async def remove(
    table: Literal["persons", "embeddings", "samples"],
    key: str,
    confirm: bool = False,
    s: Supervisor = S,
) -> Any:
    if not confirm:
        raise HTTPException(409, "Confirm permanent deletion")
    return await db(s, table, key)
