import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class Repository:
    def __init__(self, provider: str):
        self.provider = provider
        self.lock = threading.RLock()
        self.pool: Any = None
        self.mem: Any = None
        if provider in ("memory", "sqlite"):
            target = ":memory:"
            if provider == "sqlite":
                path = Path(
                    os.environ.get(
                        "XERXES_ODIN_FILE", str(Path.home() / ".xerxes" / "odin.sqlite3")
                    )
                ).expanduser()
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                target = str(path)
            self.mem = sqlite3.connect(target, check_same_thread=False)
            self.mem.row_factory = sqlite3.Row
            sql = Path(__file__).with_name("001_vision.sql").read_text()
            self.mem.executescript(
                "PRAGMA foreign_keys=ON;PRAGMA secure_delete=ON;"
                + sql[sql.index("CREATE TABLE") :]
                .replace("vision.", "")
                .replace("embedding vector", "embedding text")
            )
        elif provider != "postgresql":
            raise ValueError("Unknown database provider")

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        if self.mem:
            with self.lock, self.mem:
                yield self.mem
        else:
            with self.lock:
                if self.pool is None:
                    from psycopg.rows import dict_row
                    from psycopg_pool import ConnectionPool

                    self.pool = ConnectionPool(
                        os.environ["XERXES_DATABASE_URL"],
                        min_size=0,
                        max_size=4,
                        timeout=3,
                        kwargs={"row_factory": dict_row, "connect_timeout": 3},
                    )
            with self.pool.connection() as db:
                db.execute("SET LOCAL search_path TO vision, public")
                yield db

    def query(self, db: Any, sql: str, *params: Any) -> list[dict[str, Any]]:
        cur = db.execute(sql if self.mem else sql.replace("?", "%s"), params)
        return [dict(r) for r in cur.fetchall()] if cur.description else []

    def close(self) -> None:
        if self.pool:
            self.pool.close()
        if self.mem:
            self.mem.close()
