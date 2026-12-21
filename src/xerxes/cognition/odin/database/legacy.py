"""Copy one authorized FaceNet member from the original ODIN PostgreSQL schema."""

import argparse
import json
import math
import os
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

from .service import Database, now


def copy_member(db: Database, source_id: str, name: str, vectors: list[tuple[str, str]]) -> int:
    pid = str(uuid5(NAMESPACE_URL, "xerxes.people/" + source_id))
    with db.transaction() as tx:
        if db.query(tx, "SELECT id FROM persons WHERE id=?", pid):
            raise ValueError("Already imported. Manage this profile in Studio.")
        db.query(
            tx,
            "INSERT INTO persons VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            pid,
            name,
            "",
            "",
            "",
            None,
            None,
            True,
            False,
            now(),
            now(),
        )
        for source, raw in vectors:
            values = [float(x) for x in json.loads(raw)]
            if len(values) != 512 or not 0.99 < math.hypot(*values) < 1.01:
                raise ValueError("Expected a normalized 512-dimensional FaceNet vector")
            eid = str(uuid5(NAMESPACE_URL, pid + "/" + source))
            db.query(
                tx,
                "INSERT INTO face_embeddings VALUES(?,?,NULL,?,?,?,?,?)",
                eid,
                pid,
                json.dumps(values),
                "FaceNet",
                "vggface2-160-m20",
                0,
                now(),
            )
        db.query(
            tx,
            "INSERT INTO audit_log VALUES(?,?,?,?,?)",
            str(uuid4()),
            "legacy_import",
            pid,
            "admin",
            now(),
        )
    return len(vectors)


def main() -> None:
    import psycopg

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("person_id")
    parser.add_argument("--confirm-consent", action="store_true", required=True)
    opts = parser.parse_args()
    with psycopg.connect(os.environ["ODIN_SOURCE_URL"]) as src:
        src.execute("SET TRANSACTION READ ONLY")
        row: Any = src.execute(
            "SELECT person_id,full_name FROM xerxes.people WHERE person_id::text=%s",
            (opts.person_id,),
        ).fetchone()
        if not row:
            raise ValueError("Unknown source person ID")
        rows = src.execute(
            """SELECT e.source,e.embedding::text FROM xerxes.face_embeddings e
            JOIN xerxes.ai_models m ON e.model_id=m.model_id
            WHERE e.person_id=%s AND m.model_name='FaceNet'""",
            (row[0],),
        ).fetchall()
    provider = os.getenv("XERXES_ODIN_DB", "sqlite")
    if provider not in ("sqlite", "postgresql"):
        raise ValueError("Choose a persistent destination")
    db = Database(provider)
    try:
        count = copy_member(db, str(row[0]), row[1], rows)
        print(f"Imported one inactive profile with {count} vectors. Review in Studio.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
