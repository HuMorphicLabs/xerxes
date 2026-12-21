import json
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from xerxes.cognition.odin.database.legacy import copy_member
from xerxes.cognition.odin.database.service import Database


def picture() -> bytes:
    buf = BytesIO()
    Image.linear_gradient("L").save(buf, "PNG")
    return buf.getvalue()


def test_enroll(client: TestClient) -> None:
    path = "/api/v1/odin/persons"
    assert client.get(path, headers={"Authorization": ""}).status_code == 401
    assert (
        client.post(path, json={}, headers={"Authorization": "Bearer test-reader"}).status_code
        == 403
    )
    r = client.post(path, json={"full_name": "Aster Test"})
    assert r.status_code == 201, r.text
    item = path + "/" + r.json()["id"]

    def upload(data: bytes) -> Any:
        return client.post(item + "/samples", content=data, headers={"Content-Type": "image/png"})

    assert upload(picture()).status_code == 422
    assert client.patch(
        item, json={"consent": True, "active": True, "department": "Lab"}
    ).is_success
    assert upload(b"invalid").status_code == 422
    result = upload(picture())
    assert result.status_code == 201, result.text
    assert not result.json()["embedded"]
    assert client.get(path + "?q=lab&active=true").json()["total"] == 1
    assert not client.get(path + "?page=2&size=1").json()["items"]
    assert client.get(item).json()["enrollment"] == "Partial"
    assert client.patch(item, json={"active": False}).is_success
    assert client.delete(item).status_code == 409
    assert client.delete(item + "?confirm=true").is_success
    assert client.get("/api/v1/odin/database/stats").json()["samples"] == 0
    assert client.get("/api/v1/odin/audit").json()


def test_rollback() -> None:
    class Fake:
        model = "fictional-fixture"
        version = "test"

        def embed(self, image: bytes) -> list[float]:
            return [0.25, 0.75]

    db = Database("memory", encoder=Fake())
    key = db.run("create", values={"full_name": "Fictional", "consent": True})["id"]
    with pytest.raises(RuntimeError), db.transaction() as tx:
        db.query(tx, "DELETE FROM persons")
        raise RuntimeError
    sample = db.run("upload", key, raw=picture())["id"]
    db.run("regenerate", sample)
    (row,) = db.run("inventory", key)
    assert "embedding" not in row
    db.run("embeddings", row["id"])
    assert db.run("inventory", key) == []
    db.run("edit", key, values={"consent": False})
    assert not db.run("gallery", key)
    db.close()


def test_missing_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("XERXES_DATABASE_URL", raising=False)
    with pytest.raises((KeyError, ImportError)):
        Database("postgresql").run("stats")


def test_photo_management(client: TestClient) -> None:
    prefix = "/api/v1/odin/"
    item = client.post(
        prefix + "persons",
        json={"full_name": "Aster", "description": "Test member", "consent": True, "active": True},
    ).json()
    person = prefix + "persons/" + item["id"]
    headers = {"Content-Type": "image/png"}
    sample = client.post(person + "/samples", content=picture(), headers=headers).json()["id"]
    path = prefix + "samples/" + sample
    before = client.get(path).content
    assert client.put(path, content=b"broken", headers=headers).status_code == 422
    assert client.get(path).content == before

    class Fixture:
        model = "fixture"
        version = "test"

        def embed(self, image: bytes) -> list[float]:
            return [0.0, 1.0]

    app: Any = client.app
    app.state.cognition.db.encoder = Fixture()
    assert client.put(path, content=picture(), headers=headers).json()["embedded"]
    assert client.post(person + "/regenerate").json() == {"count": 1}
    assert len(client.get(person + "/embeddings").json()) == 1
    assert client.post(prefix + "search", content=picture(), headers=headers).json() == [
        {"full_name": "Aster", "similarity": 1.0}
    ]
    client.patch(person, json={"active": False})
    assert not client.post(prefix + "search", content=picture(), headers=headers).json()


def test_legacy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XERXES_ODIN_FILE", str(tmp_path / "test.sqlite3"))
    db = Database("sqlite")
    with pytest.raises(ValueError):
        copy_member(db, "1", "Example", [("sample", "[0]")])
    assert db.run("stats")["people"] == 0
    assert copy_member(db, "1", "Example", [("sample", json.dumps([1] + [0] * 511))]) == 1
    db.close()
    db = Database("sqlite")
    with pytest.raises(ValueError):
        copy_member(db, "1", "Example", [])
    row = db.run("list")["items"][0]
    assert not row["active"] and row["embeddings"] == 1
    db.run("edit", row["id"], values={"consent": False})
    assert db.run("stats")["embeddings"] == 0
    db.close()


def test_odin_team_mode(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from xerxes.api.server import create_app
    from xerxes.configuration.settings import XerxesSettings

    monkeypatch.setenv("XERXES_ADMIN_TOKEN", "test-admin")
    monkeypatch.setenv("XERXES_ODIN_ONLY", "1")
    monkeypatch.setenv("XERXES_ODIN_ENCODER", "off")
    monkeypatch.setenv("XERXES_ODIN_DB", "sqlite")
    monkeypatch.setenv("XERXES_ODIN_FILE", str(tmp_path / "team.sqlite3"))
    with TestClient(
        create_app(XerxesSettings(profile="mock", runtime_dir=tmp_path)),
        headers={"Authorization": "Bearer test-admin"},
    ) as api:
        assert api.get("/api/v1/odin/database/health").json()["connected"]
        for name in ("echo", "vesper", "kratos", "eblis"):
            assert api.post("/api/v1/cognition/services/" + name + "/start").status_code == 422
