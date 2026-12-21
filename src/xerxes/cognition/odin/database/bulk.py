"""Import the original xerxes schema into Studio's vision schema in one transaction."""

import argparse
import os
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

from .service import now


def migrate(conn: Any) -> dict[str, int]:
    with conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        conn.execute("SET LOCAL lock_timeout = '5s'")
        conn.execute("SELECT pg_advisory_xact_lock(7398602123)")
        native = conn.execute("""SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname='vector')
        OR EXISTS(SELECT 1 FROM pg_available_extensions WHERE name='vector')""").fetchone()[0]
        existing = conn.execute("""SELECT udt_name FROM information_schema.columns
        WHERE table_schema='vision' AND table_name='face_embeddings'
        AND column_name='embedding'""").fetchone()
        if existing:
            native = existing[0] == "vector"
        schema = Path(__file__).with_name("001_vision.sql").read_text(encoding="utf8")
        if not native:
            schema = schema.split("\n", 1)[1].replace("embedding vector", "embedding jsonb")
        conn.execute(schema)
        conn.execute(Path(__file__).with_name("002_legacy.sql").read_text(encoding="utf8"))
        conn.execute("""CREATE TABLE IF NOT EXISTS vision.odin_imports (
            id text PRIMARY KEY, imported_at text NOT NULL)""")
        people = conn.execute(
            "SELECT person_id::text,full_name,to_jsonb(p) FROM xerxes.people p ORDER BY person_id"
        ).fetchall()
        total = conn.execute("SELECT count(*) FROM xerxes.face_embeddings").fetchone()[0]
        conn.execute("""CREATE TEMP TABLE import_map(source_id text PRIMARY KEY,
             target_id text UNIQUE, fresh boolean) ON COMMIT DROP""")
        added = 0
        for sid, name, info in people:
            if not name or not name.strip():
                raise ValueError("Source member has no name")
            pid = str(uuid5(NAMESPACE_URL, "xerxes.people/" + sid))
            fresh = not conn.execute(
                """SELECT id FROM vision.odin_imports WHERE id=%s
                    UNION ALL SELECT id FROM vision.persons WHERE id=%s""",
                (pid, pid),
            ).fetchone()
            conn.execute("INSERT INTO import_map VALUES(%s,%s,%s)", (sid, pid, fresh))
            if not fresh:
                continue

            def field(key: str, info: Any = info) -> str:
                value = info.get(key)
                return value if isinstance(value, str) else ""

            conn.execute(
                """INSERT INTO vision.persons
                (id,full_name,role,department,organization,email,description,consent,active,created_at,updated_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,false,false,%s,%s)""",
                (
                    pid,
                    name,
                    field("role"),
                    field("department"),
                    field("organization"),
                    field("email") or None,
                    field("description") or field("about") or field("notes") or None,
                    now(),
                    now(),
                ),
            )
            conn.execute(
                "INSERT INTO vision.audit_log VALUES(%s,'legacy_import',%s,'admin',%s)",
                (str(uuid4()), pid, now()),
            )
            added += 1
        conn.execute(
            """INSERT INTO vision.odin_imports SELECT target_id,%s FROM import_map
                        ON CONFLICT DO NOTHING""",
            (now(),),
        )
        payload = "translate(e.embedding::text,'{}','[]')"
        cast = "::vector" if native else "::jsonb"
        conn.execute(
            """CREATE TEMP TABLE incoming ON COMMIT DROP AS
            SELECT gen_random_uuid()::text AS id,i.target_id AS person_id,"""
            + payload
            + cast
            + """ AS embedding,
              m.model_name AS model,i.fresh
            FROM xerxes.face_embeddings e
            JOIN xerxes.ai_models m ON m.model_id=e.model_id
            JOIN import_map i ON i.source_id=e.person_id::text"""
        )
        invalid_vector = (
            "vector_norm(embedding)=0 OR (lower(model)='facenet' AND vector_dims(embedding)<>512)"
            if native
            else """
            (lower(model)='facenet' AND jsonb_array_length(embedding)<>512)
            OR EXISTS(SELECT FROM jsonb_array_elements(embedding) x WHERE jsonb_typeof(x)<>'number')
            OR NOT EXISTS(SELECT FROM jsonb_array_elements(embedding) x WHERE x <> '0'::jsonb)"""
        )
        count, invalid = conn.execute(
            """SELECT count(*),count(*) FILTER (WHERE embedding IS NULL
            OR model IS NULL OR """
            + invalid_vector
            + """) FROM incoming"""
        ).fetchone()
        if count != total or invalid:
            raise ValueError("Unlinked or invalid source embeddings. Import cancelled.")
        imported = conn.execute(
            """INSERT INTO vision.face_embeddings
            (id,person_id,sample_id,embedding,model,version,quality,created_at)
            SELECT id,person_id,NULL,embedding,
                CASE WHEN lower(model)='facenet' THEN 'FaceNet' ELSE model END,
                CASE WHEN lower(model)='facenet' THEN 'vggface2-160-m20' ELSE 'legacy' END,
                0,%s FROM incoming WHERE fresh""",
            (now(),),
        ).rowcount
        verified = conn.execute("""SELECT count(*) FROM incoming i JOIN vision.face_embeddings v
            ON i.id=v.id AND i.person_id=v.person_id AND i.embedding=v.embedding
            WHERE i.fresh""").fetchone()[0]
        if verified != imported:
            raise ValueError("Vector verification failed")
        return {
            "source_people": len(people),
            "source_embeddings": total,
            "new_people": added,
            "verified_new_embeddings": verified,
            "preserved_members": len(people) - added,
        }


def main() -> None:
    import psycopg
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", required=True, action="store_true")
    parser.parse_args()
    load_dotenv(".env.odin")
    with psycopg.connect(os.environ["XERXES_DATABASE_URL"], connect_timeout=5) as conn:
        report = migrate(conn)
    print(report)


if __name__ == "__main__":
    main()
