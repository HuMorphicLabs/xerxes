"""Shared, local-only enrollment service for Studio and directory imports."""

import base64
import hashlib
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field

from ..database.model_cache import model

ROOT = Path(__file__).resolve().parents[1] / "data"


class Member(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, str_strip_whitespace=True, str_max_length=160
    )
    full_name: str = Field(min_length=1)
    member_code: str = Field(pattern=r"^[A-Z0-9_-]{1,64}$")
    category: Literal[
        "faculty", "department_head", "club_administrator", "club_member", "student", "visitor"
    ]
    priority_level: int = Field(ge=0, le=10)
    consent_granted: bool
    preferred_name: str | None = None
    designation: str | None = None
    department: str | None = None
    organization: str | None = None
    club_name: str | None = None
    club_role: str | None = None
    description: str = Field(default="", max_length=4000)
    preferred_language: str = "English"
    permanent_memory: str = Field(default="", max_length=8000)
    metadata: dict[str, Any] = Field(default_factory=dict)


def child(parent, name):
    p = (parent / name).resolve(strict=True)
    if p.parent != parent.resolve() or p.name != name:
        raise ValueError("Invalid path")
    return p


def folder(name):
    path = child(ROOT, name)
    doc = child(path, "details.json")
    if doc.stat().st_size > 65536:
        raise ValueError("Metadata too large")
    member = Member.model_validate_json(doc.read_bytes())
    return member, image_files(path)


def image_files(path):
    images = child(path, "images") if (path / "images").is_dir() else path
    files = [
        child(images, p.name)
        for p in sorted(images.iterdir())
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    ]
    return files


def normalize(raw):
    if len(raw) > 12000000:
        raise ValueError("Oversize")
    with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as im:
        if im.width * im.height > 20000000:
            raise ValueError("Oversize")
        img = ImageOps.exif_transpose(im).convert("RGB")
        img.thumbnail((1280, 1280))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=94)
    return out.getvalue()


def analyze(raw):
    data = normalize(raw)
    metrics = []
    faces = model().detect(data, metrics)
    if len(faces) != 1:
        raise ValueError("Expected one face")
    box, crop, conf = faces[0]
    if crop is None:
        # A tilted input gets one chance in each direction. Only the original file
        # can produce a candidate, regardless of how many orientations succeed.
        im = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
        h, w = im.shape[:2]
        for angle in (-18, 18):
            rot = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 0.88)
            test = cv2.warpAffine(im, rot, (w, h))
            info = []
            retry = model().detect(cv2.imencode(".jpg", test)[1].tobytes(), info)
            if len(retry) == 1 and retry[0][1] is not None:
                box, crop, conf = retry[0]
                metrics = info
                break
    if crop is None or min(box[2:]) < 60:
        raise ValueError("Pose, blur or resolution")
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    light = float(gray.mean())
    if light < 40 or light > 225:
        raise ValueError("Lighting")
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    quality = (
        0.35 * conf
        + 0.25 * min(1, sharp / 200)
        + 0.2 * min(1, min(box[2:]) / 200)
        + 0.2 * (1 - abs(128 - light) / 128)
    )
    pose = metrics[0]
    if not 0.35 < pose["mouth_height"] < 2.1 or not 0.28 < pose["mouth_width"] < 1.7:
        raise ValueError("Landmark geometry")
    # Low local texture across the eye and mouth bands flags possible occlusion.
    bands = [gray[38:64, 20:55], gray[38:64, 57:92], gray[78:103, 28:84]]
    texture = min(float(b.std()) for b in bands)
    if texture < 4:
        raise ValueError("Possible occlusion")
    quality *= min(1.0, 0.8 + texture / 80)
    vec = np.array(model().vector(crop))
    return (
        data,
        vec,
        quality,
        dict(light=light, sharpness=sharp, confidence=conf, texture=texture, **pose),
    )


def enroll(db, req):
    if req.get("folder"):
        member, files = folder(req["folder"])
    else:
        member = Member.model_validate(req["details"])
        files = req["images"]
    if not member.consent_granted:
        raise ValueError("Explicit consent required")
    code = member.member_code
    old = db.execute(
        "SELECT p.id,p.consent,p.full_name FROM odin_admin.profiles a JOIN vision.persons p ON p.id=a.person_id WHERE member_code=%s",
        (code,),
    ).fetchone()
    action = req.get("action", "preview")
    if action not in ("preview", "skip", "update", "reenroll"):
        raise ValueError("Invalid action")
    if old and action == "skip":
        return dict(status="Already registered")
    if old and (not old["consent"] or old["full_name"] != member.full_name):
        raise ValueError("Check existing identity and consent")
    if (
        not old
        and db.execute(
            "SELECT id FROM vision.persons WHERE lower(full_name)=lower(%s)", (member.full_name,)
        ).fetchone()
    ):
        raise ValueError("Existing name requires manual review")
    if not old and action in ("update", "reenroll"):
        raise ValueError("Member code not registered")
    pid = old["id"] if old else str(uuid4())
    profile = member.model_dump(
        exclude={
            "permanent_memory",
            "consent_granted",
            "full_name",
            "description",
            "department",
            "organization",
            "designation",
        }
    )
    now = datetime.now(UTC).isoformat()
    warnings = {}
    selected = []
    candidates = []
    if len(files) > 300:
        raise ValueError("Use at most 300 images per batch")
    if action != "update":
        for i, file in enumerate(files):
            try:
                if isinstance(file, Path) and file.stat().st_size > 12000000:
                    raise ValueError("Oversize")
                raw = (
                    file.read_bytes()
                    if isinstance(file, Path)
                    else base64.b64decode(file, validate=True)
                )
                data, v, q, metrics = analyze(raw)
                digest = hashlib.sha256(data).hexdigest()
                if any(digest == x[3] or x[1] @ v > 0.985 for x in candidates):
                    raise ValueError("Duplicate")
                candidates.append((i, v, q, digest, metrics))
            except (OSError, ValueError, cv2.error, Image.DecompressionBombError) as exc:
                warnings[str(i + 1)] = str(exc) if isinstance(exc, ValueError) else "Invalid image"
        if candidates:
            matrix = np.stack([x[1] for x in candidates])
            center = matrix[(matrix @ matrix.T > 0.4).sum(axis=1).argmax()]
            pool = []
            for x in candidates:
                if x[1] @ center < 0.38:
                    warnings[str(x[0] + 1)] = "Identity review"
                else:
                    pool.append(x)
            while pool and len(selected) < 20:
                best = max(
                    range(len(pool)),
                    key=lambda i: (
                        pool[i][2]
                        + 0.12
                        * min(
                            (
                                min(
                                    1.0,
                                    sum(
                                        abs(pool[i][4][k] - y[4][k])
                                        for k in ("yaw", "pitch", "mouth_width")
                                    )
                                    + abs(pool[i][4]["light"] - y[4]["light"]) / 150,
                                )
                                for y in selected
                            ),
                            default=0.0,
                        )
                        - 0.24 * max((pool[i][1] @ y[1] for y in selected), default=0)
                    ),
                )
                selected.append(pool.pop(best))
        result = dict(
            total=len(files),
            valid=len(candidates) - sum(v == "Identity review" for v in warnings.values()),
            selected=[x[0] + 1 for x in selected],
            warnings=warnings,
            existing=bool(old),
        )
        if len(selected) < 20:
            return dict(result, status="Incomplete — add more suitable photos")
        if action == "preview":
            return dict(result, status="Ready")
        if old:
            refs = [
                np.array(json.loads(row["v"]))
                for row in db.execute(
                    "select embedding::text v from odin_arc.features where person_id=%s", (pid,)
                )
            ]
            if not refs or max(center @ ref for ref in refs) < 0.5:
                raise ValueError("Re-enrollment identity needs review")
    if not old:
        if db.execute(
            "SELECT 1 FROM odin_arc.features WHERE embedding <=> %s::vector < 0.50 LIMIT 1",
            (json.dumps(center.tolist()),),
        ).fetchone():
            raise ValueError("Possible existing identity. Review before enrollment.")
        db.execute(
            "INSERT INTO vision.persons(id,full_name,role,department,organization,email,description,consent,active,created_at,updated_at) VALUES(%s,%s,'','','',NULL,'',true,false,%s,%s)",
            (pid, member.full_name, now, now),
        )
    if not db.execute(
        "UPDATE vision.persons SET role=%s,department=%s,organization=%s,description=%s,updated_at=%s WHERE id=%s AND consent RETURNING id",
        (
            member.designation or "",
            member.department or "",
            member.organization or "",
            member.description,
            now,
            pid,
        ),
    ).fetchone():
        raise ValueError("Member changed")
    db.execute(
        "INSERT INTO odin_admin.profiles VALUES(%s,%s,%s) ON CONFLICT(person_id) DO UPDATE SET details=excluded.details",
        (pid, code, json.dumps(profile)),
    )
    if not old and member.permanent_memory:
        db.execute(
            "insert into odin_admin.conversation_memory values(%s,'permanent',%s,NULL)",
            (pid, member.permanent_memory),
        )
    if selected:
        db.execute("delete from odin_arc.features where person_id=%s", (pid,))
        chosen = {entry[0] for entry in selected}
        legacy={}
        if old:
            for sample in db.execute("SELECT id,image FROM vision.face_samples WHERE person_id=%s",(pid,)):
                legacy[hashlib.sha256(bytes(sample["image"])).hexdigest()]=sample["id"]
        for i, v, q, digest, metrics in selected + pool:
            file = files[i]
            data = normalize(
                file.read_bytes()
                if isinstance(file, Path)
                else base64.b64decode(file, validate=True)
            )
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Image changed")
            found = db.execute(
                "SELECT s.id,s.person_id FROM odin_admin.images i JOIN vision.face_samples s ON s.id=i.sample_id WHERE digest=%s",
                (digest,),
            ).fetchone()
            if found and found["person_id"] != pid:
                raise ValueError("Photo already registered")
            sid = found["id"] if found else str(uuid4())
            if not found and legacy and isinstance(file,Path):
                from ..database.standalone import photo
                existing=legacy.get(hashlib.sha256(photo(file)[0]).hexdigest())
                if existing:
                    sid=existing
                    found=True
                    db.execute("INSERT INTO odin_admin.images VALUES(%s,%s,%s) ON CONFLICT(sample_id) DO NOTHING",(sid,digest,json.dumps(metrics)))
            if not found:
                db.execute(
                    "INSERT INTO vision.face_samples(id,person_id,image,quality,created_at) VALUES(%s,%s,%s,%s,%s)",
                    (sid, pid, data, q, now),
                )
                db.execute(
                    "INSERT INTO odin_admin.images VALUES(%s,%s,%s)",
                    (sid, digest, json.dumps(metrics)),
                )
            if i not in chosen:
                continue
            db.execute(
                "insert into odin_arc.features(sample_id,person_id,embedding) values(%s,%s,%s::vector)",
                (sid, pid, json.dumps(v.tolist())),
            )
    db.execute(
        "insert into odin_admin.identity_events(id,person_id,event) values(%s,%s,%s)",
        (str(uuid4()), pid, action if old else "enrolled"),
    )
    return {"status": "Saved", "embeddings": len(selected), "warnings": warnings}
