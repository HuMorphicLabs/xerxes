"""Reconcile a trusted ODIN Database export with previously recovered Studio members."""

import argparse
import hashlib
import io
import json
import math
import os
import struct
import zipfile
from collections import Counter
from importlib import import_module
from pathlib import Path
from typing import Any
from uuid import uuid4

from ..enrollment.images import validate
from .service import now


def fingerprint(vector: list[float]) -> bytes:
    if len(vector) != 512 or not 0.999 < math.hypot(*vector) < 1.001:
        raise ValueError("Invalid FaceNet vector")
    return hashlib.sha256(struct.pack("<512f", *vector)).digest()


def safe_child(folder: Path, name: str) -> Path:
    if not name or name in (".", "..") or any(c in name for c in "/\\:"):
        raise ValueError("Invalid export path")
    f = (folder / name).resolve(strict=True)
    if f.parent != folder.resolve(strict=True):
        raise ValueError("File outside source directory")
    return f


def profiles(folder: Path, name: str) -> dict[str, str]:
    candidates = list(folder.glob("*.json"))
    if not candidates:
        return {}
    if len(candidates) != 1:
        raise ValueError("Ambiguous profile")
    src = json.loads(safe_child(folder, candidates[0].name).read_text(encoding="utf-8-sig"))

    def norm(s: str) -> str:
        return " ".join(s.replace("_", " ").casefold().split())

    if norm(src["display_name"]) != norm(name):
        raise ValueError("Profile identity mismatch")
    about = "\n\n".join(
        x
        for x in [
            src.get("description"),
            "Interaction preferences — " + src["interaction_preferences"]
            if src.get("interaction_preferences")
            else "",
        ]
        if x
    )
    return {
        "description": about,
        "department": src.get("department", ""),
        "organization": src.get("organization", ""),
        "role": " · ".join(
            dict.fromkeys(x for x in [src.get("designation"), src.get("relationship_role")] if x)
        ),
    }


def load_export(root: Path) -> list[dict[str, Any]]:
    torch = import_module("torch")
    output = []
    with zipfile.ZipFile(root / "embeddings.zip") as archive:
        for entry in archive.infolist():
            if not entry.filename.endswith(".pt"):
                continue
            if entry.file_size > 16 * 1024 * 1024:
                raise ValueError("Oversized export")
            raw = archive.read(entry)
            if raw != safe_child(root / "embeddings", Path(entry.filename).name).read_bytes():
                raise ValueError("Archive and loose export disagree")
            data = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
            if (data["model"], data["pretrained"], data["embedding_dimension"]) != (
                "InceptionResnetV1",
                "vggface2",
                512,
            ):
                raise ValueError("Incompatible model")
            name = data["person_name"]
            if (
                name != Path(entry.filename).stem
                or len(data["embeddings"]) != data["total_embeddings"]
            ):
                raise ValueError("Export metadata mismatch")
            folder = safe_child(root / "club", name)
            pairs = {
                fingerprint(item["embedding"].tolist()): item["source_image"]
                for item in data["embeddings"]
            }
            if len(pairs) != len(data["embeddings"]) or len(set(pairs.values())) != len(pairs):
                raise ValueError("Duplicate source photo or embedding")
            output.append(
                {"name": name, "folder": folder, "pairs": pairs, "fields": profiles(folder, name)}
            )
    if not output or len({r["name"] for r in output}) != len(output):
        raise ValueError("Empty or duplicate member export")
    return output


def photo(path: Path) -> tuple[bytes, float]:
    from PIL import Image, ImageOps

    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Source image exceeds 32 MiB")
    with Image.open(path, formats=["JPEG", "PNG"]) as img:
        if img.width * img.height > 50_000_000 or getattr(img, "is_animated", False):
            raise ValueError("Unsupported source image")
        img.draft("RGB", (1280, 1280))
        clean = ImageOps.exif_transpose(img).convert("RGB")
        clean.thumbnail((1280, 1280))
        out = io.BytesIO()
        clean.save(out, "JPEG", quality=95)
        return validate(out.getvalue())


def reconcile(conn: Any, records: list[dict[str, Any]], apply: bool) -> dict[str, int]:
    report: Counter[str] = Counter()
    # Keep slow file I/O outside of the write transaction.
    for row in records:
        with conn.transaction():
            members = conn.execute(
                "SELECT id,consent FROM vision.persons WHERE full_name=%s", (row["name"],)
            ).fetchall()
        if len(members) != 1:
            raise ValueError("Missing or ambiguous member. No automatic enrollment.")
        row["id"], consent = members[0]
        row["photos"] = {}
        if consent:
            for key, filename in row["pairs"].items():
                row["photos"][key] = photo(safe_child(row["folder"], filename))
    with conn.transaction(force_rollback=not apply):
        for row in sorted(records, key=lambda r: r["id"]):
            pid = row["id"]
            current = conn.execute(
                """SELECT department,organization,role,description,consent
                FROM vision.persons WHERE id=%s AND full_name=%s FOR UPDATE""",
                (pid, row["name"]),
            ).fetchone()
            if not current:
                raise ValueError("Member changed during import")
            stored = conn.execute(
                """SELECT id,embedding::text,sample_id FROM vision.face_embeddings
                WHERE person_id=%s AND model='FaceNet' AND version='vggface2-160-m20' FOR UPDATE""",
                (pid,),
            ).fetchall()
            mapping = {fingerprint(json.loads(v)): (eid, sid) for eid, v, sid in stored}
            if len(mapping) != len(stored) or not row["pairs"].keys() <= mapping.keys():
                raise ValueError("Vector mismatch. Existing Studio changes were preserved.")
            report["verified_vectors"] += len(row["pairs"])
            fields = ("department", "organization", "role", "description")
            incoming = [
                value or row["fields"].get(k) or value
                for k, value in zip(fields, current[:4], strict=True)
            ]
            changed = False
            if tuple(incoming) != current[:4]:
                if any(v and len(v) > 1000 for v in incoming):
                    raise ValueError("Oversized profile field")
                conn.execute(
                    """UPDATE vision.persons SET department=%s,organization=%s,role=%s,
                    description=%s,updated_at=%s WHERE id=%s""",
                    (*incoming, now(), pid),
                )
                report["profiles_filled"] += 1
                changed = True
            for key in row["pairs"]:
                eid, sid = mapping[key]
                if sid:
                    report["already_linked"] += 1
                elif not current[4] or key not in row["photos"]:
                    report["pending_consent"] += 1
                else:
                    image, quality = row["photos"][key]
                    sid = str(uuid4())
                    conn.execute(
                        "INSERT INTO vision.face_samples VALUES(%s,%s,%s,%s,%s)",
                        (sid, pid, image, quality, now()),
                    )
                    conn.execute(
                        "UPDATE vision.face_embeddings SET sample_id=%s,quality=%s WHERE id=%s",
                        (sid, quality, eid),
                    )
                    report["photos_linked"] += 1
                    changed = True
            if changed:
                conn.execute(
                    "INSERT INTO vision.audit_log VALUES(%s,'standalone_import',%s,'admin',%s)",
                    (str(uuid4()), pid, now()),
                )
            report["members"] += 1
    return dict(report)


def main() -> None:
    import psycopg
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    load_dotenv(".env.odin")
    records = load_export(args.database)
    with psycopg.connect(os.environ["XERXES_DATABASE_URL"], connect_timeout=5) as conn:
        print("Applied" if args.apply else "Dry run", reconcile(conn, records, args.apply))


if __name__ == "__main__":
    main()
