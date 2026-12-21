import json
import math
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from ..enrollment.images import validate
from ..interfaces import FaceEncoder
from .repository import Repository
from .schemas import Person


def now() -> str:
    return datetime.now(UTC).isoformat()


def uid() -> str:
    return str(uuid4())


class Database(Repository):
    def __init__(self, provider: str, retention: int = 90, encoder: FaceEncoder | None = None):
        super().__init__(provider)
        self.retention = retention
        self.encoder = encoder

    def run(
        self,
        op: str,
        key: str = "",
        values: dict[str, Any] | None = None,
        raw: bytes = b"",
        q: str = "",
        active: bool | None = None,
        page: int = 1,
        size: int = 10,
    ) -> Any:
        with self.transaction() as db:

            def query(sql: str, *args: Any) -> list[dict[str, Any]]:
                return self.query(db, sql, *args)

            def one(sql: str, *args: Any) -> dict[str, Any]:
                rows = query(sql, *args)
                if not rows:
                    raise LookupError("Record not found")
                return rows[0]

            def audit(subject: str) -> None:
                query("INSERT INTO audit_log VALUES(?,?,?,?,?)", uid(), op, subject, "admin", now())
                query(
                    "DELETE FROM audit_log WHERE created_at<?",
                    (datetime.now(UTC) - timedelta(days=self.retention)).isoformat(),
                )

            def person(pid: str) -> dict[str, Any]:
                return one(
                    "SELECT * FROM persons WHERE id=?" + ("" if self.mem else " FOR UPDATE"), pid
                )

            if op == "stats":
                return one("""SELECT (SELECT COUNT(*) FROM persons) AS people,
     (SELECT COUNT(*) FROM persons WHERE active) AS active,
     (SELECT COUNT(*) FROM face_embeddings) AS embeddings,
     (SELECT COUNT(*) FROM face_samples) AS samples,
     (SELECT MAX(created_at) FROM audit_log) AS modified""")
            if op == "audit":
                return query("SELECT * FROM audit_log ORDER BY created_at DESC LIMIT 100")
            if op == "objects":
                return query("SELECT * FROM objects ORDER BY label LIMIT 100")
            if op in ("list", "get"):
                term = "%" + q.lower() + "%"
                where = (
                    " WHERE id=?"
                    if op == "get"
                    else " WHERE lower(full_name || ' ' || department || ' ' "
                    "|| organization || ' ' || role || ' ' || coalesce(email,'')) LIKE ?"
                )
                args: list[Any] = [key if op == "get" else term]
                if active is not None:
                    where += " AND active=?"
                    args.append(active)
                total = one("SELECT COUNT(*) AS n FROM persons" + where, *args)["n"]
                rows = query(
                    """SELECT p.*,(SELECT COUNT(*) FROM face_samples
                    WHERE person_id=p.id) AS samples,
      (SELECT COUNT(*) FROM face_embeddings WHERE person_id=p.id) AS embeddings FROM persons p"""
                    + where
                    + " ORDER BY full_name,id LIMIT ? OFFSET ?",
                    *args,
                    size,
                    (page - 1) * size,
                )
                for row in rows:
                    for field in ("active", "consent"):
                        row[field] = bool(row[field])
                    row["enrollment"] = (
                        "No consent"
                        if not row["consent"]
                        else "Complete"
                        if row["embeddings"] >= 20
                        else "Partial"
                        if row["samples"] or row["embeddings"]
                        else "Pending"
                    )
                if op == "get":
                    if not rows:
                        raise LookupError
                    return rows[0]
                return {"items": rows, "total": total, "page": page}
            if op in ("create", "edit"):
                current = {}
                if op == "edit":
                    old = person(key)
                    current = {k: old[k] for k in Person.model_fields}
                obj = Person.model_validate({**current, **(values or {})})
                fields = (
                    obj.full_name,
                    obj.role,
                    obj.department,
                    obj.organization,
                    obj.email,
                    obj.description,
                    obj.consent,
                    obj.active,
                )
                if op == "create":
                    key = uid()
                    query(
                        "INSERT INTO persons VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        key,
                        *fields,
                        now(),
                        now(),
                    )
                else:
                    query(
                        "UPDATE persons SET full_name=?,role=?,department=?,organization=?,"
                        "email=?,description=?,consent=?,active=?,updated_at=? WHERE id=?",
                        *fields,
                        now(),
                        key,
                    )
                    if current.get("consent") and not obj.consent:
                        query("DELETE FROM face_embeddings WHERE person_id=?", key)
                        query("DELETE FROM face_samples WHERE person_id=?", key)
                audit(key)
                return one("SELECT * FROM persons WHERE id=?", key)
            if op in ("persons", "embeddings", "samples"):
                table = {
                    "persons": "persons",
                    "embeddings": "face_embeddings",
                    "samples": "face_samples",
                }[op]
                if not query("DELETE FROM " + table + " WHERE id=? RETURNING id", key):
                    raise LookupError
                audit(key)
                return {"deleted": key}
            if op == "inventory":
                return query(
                    "SELECT id,person_id,sample_id,model,version,quality,created_at "
                    "FROM face_embeddings WHERE person_id=? ORDER BY created_at",
                    key,
                )
            if op == "gallery":
                return query(
                    "SELECT id,quality,created_at FROM face_samples "
                    "WHERE person_id=? ORDER BY created_at",
                    key,
                )
            if op == "image":
                return bytes(one("SELECT image FROM face_samples WHERE id=?", key)["image"])
            if op == "match":
                if not self.encoder:
                    raise ValueError("Encoder unavailable")
                probe, _ = validate(raw)
                vec = self.encoder.embed(probe)
                if not vec or not all(map(math.isfinite, vec)):
                    raise ValueError("Invalid embedding")
                args = [self.encoder.model, self.encoder.version]
                base = " FROM face_embeddings e JOIN persons p ON p.id=e.person_id "
                base += "WHERE p.active AND p.consent AND e.model=? AND e.version=?"
                if (
                    self.mem
                    or one("""SELECT udt_name FROM information_schema.columns
                    WHERE table_schema='vision' AND table_name='face_embeddings'
                    AND column_name='embedding'""")["udt_name"]
                    == "jsonb"
                ):
                    scores: dict[str, float] = {}
                    for r in query("SELECT p.id,p.full_name,e.embedding" + base, *args):
                        other = json.loads(r["embedding"]) if self.mem else r["embedding"]
                        norm = math.hypot(*vec) * math.hypot(*other)
                        if norm and len(vec) == len(other):
                            score = sum(a * b for a, b in zip(vec, other, strict=True)) / norm
                            scores[r["id"]] = max(scores.get(r["id"], -1), score)
                    return [
                        {"full_name": person(pid)["full_name"], "similarity": scores[pid]}
                        for pid in sorted(scores, key=lambda x: -scores[x])[:5]
                    ]
                return query(
                    "SELECT p.full_name,MAX(1-(e.embedding <=> ?::vector)) AS similarity"
                    + base
                    + " GROUP BY p.id,p.full_name ORDER BY similarity DESC LIMIT 5",
                    json.dumps(vec),
                    *args,
                )
            if op == "rebuild":
                if not person(key)["consent"]:
                    raise ValueError("Consent required")
                if not self.encoder:
                    raise ValueError("No face encoder configured")
                photos = query("SELECT id,image,quality FROM face_samples WHERE person_id=?", key)
                if not photos:
                    raise ValueError("Upload a reference photo first")
                for photo in photos:
                    self.encode(db, key, photo["id"], bytes(photo["image"]), photo["quality"])
                audit(key)
                return {"count": len(photos)}
            if op in ("upload", "regenerate", "replace"):
                if op == "replace":
                    sample = one("SELECT * FROM face_samples WHERE id=?", key)
                    pid = sample["person_id"]
                    if not person(pid)["consent"]:
                        raise ValueError("Consent required")
                    image, quality = validate(raw)
                    if not query(
                        "UPDATE face_samples SET image=?,quality=?,created_at=? "
                        "WHERE id=? RETURNING id",
                        image,
                        quality,
                        now(),
                        key,
                    ):
                        raise LookupError
                    query("DELETE FROM face_embeddings WHERE sample_id=?", key)
                elif op == "upload":
                    pid = key
                    if not person(pid)["consent"]:
                        raise ValueError("Consent required")
                    image, quality = validate(raw)
                    key = uid()
                    query(
                        "INSERT INTO face_samples VALUES(?,?,?,?,?)",
                        key,
                        pid,
                        image,
                        quality,
                        now(),
                    )
                else:
                    sample = one("SELECT * FROM face_samples WHERE id=?", key)
                    pid = sample["person_id"]
                    if not person(pid)["consent"]:
                        raise ValueError("Consent required")
                    current_photo = one("SELECT image,quality FROM face_samples WHERE id=?", key)
                    image, quality = bytes(current_photo["image"]), current_photo["quality"]
                if self.encoder:
                    self.encode(db, pid, key, image, quality)
                elif op == "regenerate":
                    raise ValueError("No face encoder configured")
                audit(key)
                return {"id": key, "quality": quality, "embedded": bool(self.encoder)}
            raise ValueError("Unknown operation")

    def encode(self, db: Any, pid: str, key: str, image: bytes, quality: float) -> None:
        assert self.encoder is not None
        vector = [float(x) for x in self.encoder.embed(image)]
        if not vector or not all(map(math.isfinite, vector)):
            raise ValueError("Invalid embedding")
        self.query(
            db,
            """INSERT INTO face_embeddings VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(sample_id,model,version) DO UPDATE SET embedding=excluded.embedding,
        quality=excluded.quality,created_at=excluded.created_at""",
            uid(),
            pid,
            key,
            json.dumps(vector),
            self.encoder.model,
            self.encoder.version,
            quality,
            now(),
        )
