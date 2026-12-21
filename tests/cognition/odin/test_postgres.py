import os
from pathlib import Path

import pytest

from xerxes.cognition.odin.database.service import Database


def test_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    uri = os.getenv("XERXES_TEST_POSTGRES")
    if not uri:
        pytest.skip("Dedicated ephemeral pgvector instance required")
    monkeypatch.setenv("XERXES_DATABASE_URL", uri)
    db = Database("postgresql")
    with db.transaction() as conn:
        conn.execute(Path("src/xerxes/cognition/odin/database/001_vision.sql").read_text())
    try:
        item = db.run("create", values={"full_name": "Fictional Test"})
        assert db.run("get", item["id"])["full_name"] == "Fictional Test"
        db.run("persons", item["id"])
    finally:
        db.close()
