"""A separate, additive Buffalo S index. FaceNet remains independently usable."""

import json
import math
from typing import Any

from .service import Database

SEARCH = """
WITH candidates AS MATERIALIZED (
 SELECT f.person_id,f.embedding FROM odin_arc.features f
 JOIN vision.persons p ON p.id=f.person_id
 WHERE p.active AND p.consent
 ORDER BY f.embedding::halfvec(512) <=> ?::halfvec(512)
 LIMIT 40
)
SELECT person_id,max(1-(embedding <=> ?::vector(512))) AS score
FROM candidates GROUP BY person_id ORDER BY score DESC,person_id LIMIT 2
"""


def evaluate(db: Database, vector: list[float]) -> tuple[str | None, float | None, str]:
    if len(vector) != 512 or not 0.999 < math.hypot(*vector) < 1.001:
        raise ValueError("Expected a unit 512-vector")
    raw = json.dumps(vector, allow_nan=False)
    with db.transaction() as conn:
        db.query(conn, "SET LOCAL hnsw.ef_search=40")
        rows = db.query(conn, SEARCH, raw, raw)
    if not rows:
        return None, None, "empty"
    score = float(rows[0]["score"])
    if score < 0.50:
        return None, score, "weak"
    if len(rows) > 1 and rows[0]["score"] - rows[1]["score"] < 0.08:
        return None, score, "ambiguous"
    return str(rows[0]["person_id"]), score, "matched"


def ranked(db: Database, vector: list[float]) -> tuple[str, float] | None:
    pid, score, _ = evaluate(db, vector)
    return (pid, score) if pid and score is not None else None


def match(db: Database, vector: list[float]) -> str | None:
    hit = ranked(db, vector)
    return hit[0] if hit else None


def search(db: Database, raw: bytes) -> list[dict[str, Any]]:
    from ..enrollment.images import validate
    from .model_cache import embed

    image, _ = validate(raw)
    hit = ranked(db, embed(image))
    if not hit:
        return []
    pid, score = hit
    names = authorized(db, [pid])
    return [{"full_name": names[pid], "similarity": score}] if pid in names else []


def authorized(db: Database, ids: list[str]) -> dict[str, str]:
    if not ids:
        return {}
    with db.transaction() as conn:
        people = db.query(
            conn,
            """SELECT p.id,p.full_name FROM vision.persons p
  WHERE active AND consent AND id=ANY(?::text[])
  AND EXISTS(SELECT 1 FROM odin_arc.features f WHERE f.person_id=p.id)""",
            ids,
        )
        return {p["id"]: p["full_name"] for p in people}


def sync(db: Database, model: Any, member_id: str | None = None) -> dict[str, int]:
    counts = {"added": 0, "quality_skipped": 0}
    with db.transaction() as conn:
        members = db.query(
            conn,
            """SELECT id FROM vision.persons p WHERE consent AND (?::text IS NULL OR p.id=?) AND
   (SELECT count(*) FROM odin_arc.features WHERE person_id=p.id)<20
   AND EXISTS(SELECT FROM vision.face_samples s WHERE s.person_id=p.id
   AND NOT EXISTS(SELECT FROM odin_arc.features WHERE sample_id=s.id))""",
            member_id,
            member_id,
        )
    for member in members:
        pid = member["id"]
        with db.transaction() as conn:
            pending = db.query(
                conn,
                """SELECT s.id FROM vision.face_samples s
   WHERE person_id=? AND NOT EXISTS(SELECT FROM odin_arc.features WHERE sample_id=s.id)
   ORDER BY quality DESC,s.id""",
                pid,
            )
        for sample in pending:
            with db.transaction() as conn:
                image = db.query(
                    conn,
                    """SELECT image FROM vision.face_samples s
     JOIN vision.persons p ON p.id=s.person_id
     WHERE s.id=? AND p.id=? AND consent AND
     (SELECT count(*) FROM odin_arc.features WHERE person_id=p.id)<20""",
                    sample["id"],
                    pid,
                )
            if not image:
                break
            try:
                vec = model.embed(bytes(image[0]["image"]))
            except ValueError:
                counts["quality_skipped"] += 1
                continue
            with db.transaction() as conn:
                if not db.query(
                    conn, "SELECT id FROM vision.persons WHERE id=? AND consent FOR UPDATE", pid
                ):
                    break
                inserted = db.query(
                    conn,
                    """INSERT INTO odin_arc.features(sample_id,person_id,embedding)
     SELECT id,person_id,?::vector(512) FROM vision.face_samples
     WHERE id=? AND person_id=? AND (SELECT count(*) FROM odin_arc.features WHERE person_id=?)<20
     ON CONFLICT(sample_id) DO NOTHING RETURNING sample_id""",
                    json.dumps(vec),
                    sample["id"],
                    pid,
                    pid,
                )
                counts["added"] += len(inserted)
    return counts


if __name__ == "__main__":
    from dotenv import load_dotenv

    from ..providers.arcface import ArcFace

    load_dotenv(".env.odin")
    store = Database("postgresql")
    try:
        print(sync(store, ArcFace()))
    finally:
        store.close()
