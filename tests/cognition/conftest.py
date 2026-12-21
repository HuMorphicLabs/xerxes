from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xerxes.api.server import create_app
from xerxes.configuration.settings import XerxesSettings


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[TestClient]:
    monkeypatch.setenv("XERXES_ADMIN_TOKEN", "test-admin")
    monkeypatch.setenv("XERXES_VIEWER_TOKEN", "test-reader")
    monkeypatch.setenv("XERXES_ODIN_DB", "memory")
    monkeypatch.setenv("XERXES_COGNITION", "1")
    with TestClient(
        create_app(XerxesSettings(profile="mock", runtime_dir=tmp_path)),
        headers={"Authorization": "Bearer test-admin"},
    ) as api:
        yield api
