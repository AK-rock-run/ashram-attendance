import hmac
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import face_engine
from .auth import current_member
from .db import get_db
from .face_db import FaceProfile
from .models import Member

router = APIRouter(prefix="/face", tags=["face"])

CONSENT_VERSION = "v1-draft"  # change when the approved consent wording changes
MAX_BYTES = 3 * 1024 * 1024
SAME_PERSON_MIN = 0.30  # the 3 photos must look like one person
UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads" / "faces"

admin_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)


def require_admin(key: str | None = Depends(admin_header)):
    """Temporary guard check until real guard accounts exist."""
    expected = os.environ.get("ADMIN_KEY")
    if not expected:
        raise HTTPException(503, "Admin approval is not set up (ADMIN_KEY missing)")
    if not key or not hmac.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(403, "Not allowed")


@router.get("/status")
def my_status(member: Member = Depends(current_member), db: Session = Depends(get_db)):
    profile = db.scalar(select(FaceProfile).where(FaceProfile.member_id == member.id))
    return {"status": profile.status if profile else "none"}


@router.post("/enroll")
def enroll(
    consent: bool = Form(...),
    front: UploadFile = File(...),
    left: UploadFile = File(...),
    right: UploadFile = File(...),
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
):
    if not consent:
        raise HTTPException(400, "Consent is required")

    embeddings = []
    front_bytes = b""
    for name, upload in (("front", front), ("left", left), ("right", right)):
        data = upload.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"The {name} photo is too large")
        try:
            embeddings.append(face_engine.extract_embedding(data))
        except face_engine.FaceError as e:
            raise HTTPException(422, f"{name} photo: {e}")
        if name == "front":
            front_bytes = data

    for a, b in ((0, 1), (0, 2), (1, 2)):
        if face_engine.cosine(embeddings[a], embeddings[b]) < SAME_PERSON_MIN:
            raise HTTPException(422, "The three photos do not look like the same person. Please retake them.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    final_path = UPLOAD_DIR / f"{member.id}.jpg"  # name comes from our own id, never from the upload
    tmp_path = UPLOAD_DIR / f"{member.id}.tmp"
    tmp_path.write_bytes(face_engine.to_jpeg(front_bytes))
    tmp_path.replace(final_path)

    now = datetime.now(timezone.utc)
    profile = db.scalar(select(FaceProfile).where(FaceProfile.member_id == member.id))
    if profile is None:
        profile = FaceProfile(member_id=member.id)
        db.add(profile)
    profile.embeddings = embeddings
    profile.photo_path = f"uploads/faces/{member.id}.jpg"
    profile.status = "pending"  # a new photo always needs approval again
    profile.consent_version = CONSENT_VERSION
    profile.consent_at = now
    profile.reviewed_by = None
    profile.reviewed_at = None
    db.commit()
    return {"status": "pending"}


@router.get("/admin/pending", dependencies=[Depends(require_admin)])
def pending_list(db: Session = Depends(get_db)):
    rows = db.execute(
        select(FaceProfile, Member)
        .join(Member, Member.id == FaceProfile.member_id)
        .where(FaceProfile.status == "pending")
        .order_by(FaceProfile.created_at)
    ).all()
    return [
        {"member_id": m.id, "hr_id": m.hr_id, "name": m.name, "submitted_at": p.created_at}
        for p, m in rows
    ]


@router.get("/admin/{member_id}/photo", dependencies=[Depends(require_admin)])
def photo(member_id: int):
    path = UPLOAD_DIR / f"{member_id}.jpg"
    if not path.exists():
        raise HTTPException(404, "No photo")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/admin/{member_id}/{decision}", dependencies=[Depends(require_admin)])
def decide(member_id: int, decision: Literal["approve", "reject"], db: Session = Depends(get_db)):
    profile = db.scalar(select(FaceProfile).where(FaceProfile.member_id == member_id))
    if profile is None:
        raise HTTPException(404, "No profile")
    profile.status = "approved" if decision == "approve" else "rejected"
    profile.reviewed_by = "admin key"
    profile.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"member_id": member_id, "status": profile.status}
