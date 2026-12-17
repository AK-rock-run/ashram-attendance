"""Scan at the building: face check + automatic IN/OUT.

POST /checkin  (photo + location)  -> the server picks IN or OUT from the member's last scan,
compares the face with the member's own approved profile, saves the scan, raises flags.
POST /checkin/{scan_id}/correct    -> the "Not right?" link: flips IN/OUT of your latest scan.
"""
from datetime import datetime, timedelta, timezone
from math import atan2, cos, radians, sin, sqrt
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import face_engine
from .auth import current_member
from .db import get_db
from .face_db import FaceProfile
from .models import Building, Flag, Member, Scan

router = APIRouter(prefix="/checkin", tags=["checkin"])

SCAN_DIR = Path(__file__).resolve().parents[1] / "uploads" / "scans"
MAX_BYTES = 3 * 1024 * 1024
DOUBLE_TAP_SECONDS = 20
CORRECT_WITHIN_MINUTES = 15


def _distance_m(lat1, lon1, lat2, lon2):
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 6371000 * 2 * atan2(sqrt(a), sqrt(1 - a))


def _last_scan(db: Session, member_id: int, trusted_only: bool = False):
    """trusted_only: ignore scans where the face was wrong/unknown (they have a saved photo),
    so a stranger's scan cannot flip a member's IN/OUT state."""
    q = select(Scan).where(Scan.member_id == member_id)
    if trusted_only:
        q = q.where(Scan.photo_path.is_(None))
    return db.scalar(q.order_by(Scan.scanned_at.desc(), Scan.id.desc()).limit(1))


@router.post("")
def checkin(
    photo: UploadFile = File(...),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    accuracy_m: float | None = Form(None),
    direction: Literal["IN", "OUT"] | None = Form(None),  # normally left empty: server decides
    building_id: int | None = Form(None),  # from the QR code later
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
):
    data = photo.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The photo is too large")

    scan_building_id = building_id or member.building_id
    building = db.get(Building, scan_building_id) if scan_building_id else None
    if building is None:
        raise HTTPException(404, "Building not found")

    last = _last_scan(db, member.id)
    now = datetime.now(timezone.utc)
    if last and now - last.scanned_at < timedelta(seconds=DOUBLE_TAP_SECONDS):
        raise HTTPException(429, "Already recorded just now. Please wait a moment.")

    # 1. Face: a photo without a clear face is not saved; the person simply retakes it.
    try:
        embedding = face_engine.extract_embedding(data)
    except face_engine.FaceError as e:
        raise HTTPException(422, str(e))

    reasons = []
    score = None
    profile = db.scalar(select(FaceProfile).where(FaceProfile.member_id == member.id))
    if profile is None:
        reasons.append("Face not registered")
    elif profile.status != "approved":
        reasons.append("Face not approved yet")
    else:
        score = max(face_engine.cosine(embedding, saved) for saved in profile.embeddings)
        if score < face_engine.MATCH_THRESHOLD:
            reasons.append("Face did not match")
    face_problem = bool(reasons)

    # 2. IN or OUT: opposite of the last trusted scan (first scan ever = IN)
    trusted = _last_scan(db, member.id, trusted_only=True)
    if direction is None:
        direction = "OUT" if (trusted and trusted.direction == "IN") else "IN"
    elif trusted and trusted.direction == direction:
        reasons.append(f"Repeated {direction}")

    # 3. Location
    distance = None
    if latitude is None or longitude is None:
        reasons.append("Location unavailable")
    elif not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        reasons.append("Invalid GPS coordinates")
    else:
        distance = _distance_m(building.latitude, building.longitude, latitude, longitude)
        if distance > building.radius_m:
            reasons.append("Outside assigned building")
    if accuracy_m is None:
        reasons.append("GPS accuracy unavailable")
    elif accuracy_m < 0 or accuracy_m > 100:
        reasons.append("Weak GPS accuracy")
    if building_id and building_id != member.building_id:
        reasons.append("Scanned at a different building")

    scan = Scan(
        member_id=member.id, building_id=building.id, direction=direction,
        latitude=latitude, longitude=longitude, accuracy_m=accuracy_m,
        face_score=score, status="flagged" if reasons else "ok",
    )
    db.add(scan)
    db.flush()

    # Keep the scan photo only when a guard needs to look at it (privacy: nothing else is stored).
    if face_problem:
        SCAN_DIR.mkdir(parents=True, exist_ok=True)
        path = SCAN_DIR / f"{scan.id}.jpg"
        path.write_bytes(face_engine.to_jpeg(data))
        scan.photo_path = f"scans/{scan.id}.jpg"

    if reasons:
        db.add(Flag(member_id=member.id, scan_id=scan.id, reason="; ".join(reasons), level=1, status="open"))
    db.commit()
    db.refresh(scan)

    return {
        "scan_id": scan.id,
        "name": member.name,
        "direction": scan.direction,
        "scanned_at": scan.scanned_at,
        "status": scan.status,
        "face_score": round(score, 3) if score is not None else None,
        "flags": reasons,
    }


@router.post("/{scan_id}/correct")
def correct(scan_id: int, member: Member = Depends(current_member), db: Session = Depends(get_db)):
    """The 'Not right?' link: swap IN/OUT on your own latest scan, soon after it was made."""
    scan = db.get(Scan, scan_id)
    if scan is None or scan.member_id != member.id:
        raise HTTPException(404, "Scan not found")
    last = _last_scan(db, member.id)
    if last is None or last.id != scan.id:
        raise HTTPException(409, "Only your latest scan can be corrected")
    if datetime.now(timezone.utc) - scan.scanned_at > timedelta(minutes=CORRECT_WITHIN_MINUTES):
        raise HTTPException(409, "Too late to correct. Please tell the guard.")
    scan.direction = "OUT" if scan.direction == "IN" else "IN"
    db.commit()
    return {"scan_id": scan.id, "direction": scan.direction}
