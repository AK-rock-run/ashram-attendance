"""Guard / in-charge / security accounts and the guard screen's API.

Roles:  guard (level 1) -> incharge (level 2) -> security (level 3).
A person sees open flags up to their own level. "Escalate" raises a flag's level by one.
Guard tokens are signed with a different key from member tokens, so one can never work as the other.
"""
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .auth import SECRET as MEMBER_SECRET
from .db import Base, get_db
from .face_db import FaceProfile
from .models import Building, Flag, Member, Scan

GUARD_SECRET = MEMBER_SECRET + ":guard"
ROLE_LEVEL = {"guard": 1, "incharge": 2, "security": 3}
TOKEN_HOURS = 12
UPLOADS = Path(__file__).resolve().parents[1] / "uploads"

router = APIRouter(prefix="/guard", tags=["guard"])
bearer = HTTPBearer()


class Guard(Base):
    __tablename__ = "guards"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), default="guard")  # guard, incharge, security
    building_id: Mapped[int | None] = mapped_column(ForeignKey("buildings.id"))  # empty = all buildings
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---- login (with a small wrong-password limiter, like the member login) ----
_fails: dict[str, list[datetime]] = {}
_lock = threading.Lock()
FAIL_LIMIT, FAIL_WINDOW = 8, timedelta(minutes=15)


class GuardLogin(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


@router.post("/login")
def guard_login(body: GuardLogin, db: Session = Depends(get_db)):
    key = body.username.strip().lower()
    now = datetime.now(timezone.utc)
    with _lock:
        recent = [t for t in _fails.get(key, []) if now - t < FAIL_WINDOW]
        _fails[key] = recent
        if len(recent) >= FAIL_LIMIT:
            raise HTTPException(429, "Too many tries. Please try again in a few minutes.")
    guard = db.scalar(select(Guard).where(Guard.username == key))
    ok = bool(guard and guard.active and bcrypt.checkpw(body.password.encode(), guard.password_hash.encode()))
    if not ok:
        with _lock:
            _fails.setdefault(key, []).append(now)
        raise HTTPException(401, "Wrong username or password")
    with _lock:
        _fails.pop(key, None)
    token = jwt.encode({"sub": str(guard.id), "exp": now + timedelta(hours=TOKEN_HOURS)}, GUARD_SECRET, algorithm="HS256")
    return {"token": token, "name": guard.name, "role": guard.role}


def current_guard(cred: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> Guard:
    try:
        payload = jwt.decode(cred.credentials, GUARD_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please log in again")
    guard = db.get(Guard, int(payload["sub"]))
    if guard is None or not guard.active:
        raise HTTPException(401, "Please log in again")
    return guard


def _level(g: Guard) -> int:
    return ROLE_LEVEL.get(g.role, 1)


def _building_filter(q, g: Guard, column):
    return q.where(column == g.building_id) if g.building_id else q


@router.get("/me")
def me(g: Guard = Depends(current_guard)):
    return {"name": g.name, "role": g.role, "building_id": g.building_id}


# ---- flags ----
@router.get("/flags")
def list_flags(g: Guard = Depends(current_guard), db: Session = Depends(get_db)):
    q = (
        select(Flag, Member, Scan, Building)
        .join(Member, Member.id == Flag.member_id)
        .outerjoin(Scan, Scan.id == Flag.scan_id)
        .outerjoin(Building, Building.id == Scan.building_id)
        .where(Flag.status == "open", Flag.level <= _level(g))
    )
    q = _building_filter(q, g, Scan.building_id)
    rows = db.execute(q.order_by(Flag.created_at.desc()).limit(200)).all()
    return [
        {
            "flag_id": f.id, "level": f.level, "reason": f.reason, "created_at": f.created_at,
            "member_id": m.id, "name": m.name, "hr_id": m.hr_id, "room_no": m.room_no,
            "building": b.name if b else None,
            "scan_id": s.id if s else None, "direction": s.direction if s else None,
            "face_score": round(s.face_score, 3) if s and s.face_score is not None else None,
            "has_scan_photo": bool(s and s.photo_path),
        }
        for f, m, s, b in rows
    ]


class Resolve(BaseModel):
    outcome: Literal["ok", "escalate"]
    note: str = Field(default="", max_length=200)


@router.post("/flags/{flag_id}/resolve")
def resolve_flag(flag_id: int, body: Resolve, g: Guard = Depends(current_guard), db: Session = Depends(get_db)):
    flag = db.get(Flag, flag_id)
    if flag is None or flag.status != "open" or flag.level > _level(g):
        raise HTTPException(404, "Flag not found")
    if body.outcome == "ok":
        flag.status = "resolved"
        flag.resolved_by = g.username
        flag.resolved_note = body.note.strip() or None
        if flag.scan_id:
            scan = db.get(Scan, flag.scan_id)
            if scan:
                scan.status = "ok"
    else:
        if flag.level >= 3:
            raise HTTPException(409, "Already at the highest level")
        flag.level += 1
        flag.resolved_note = (f"Escalated by {g.username}: " + body.note.strip())[:255]
    db.commit()
    return {"flag_id": flag.id, "status": flag.status, "level": flag.level}


@router.get("/scan/{scan_id}/photo")
def scan_photo(scan_id: int, g: Guard = Depends(current_guard), db: Session = Depends(get_db)):
    scan = db.get(Scan, scan_id)
    if scan is None or not scan.photo_path:
        raise HTTPException(404, "No photo")
    path = (UPLOADS / scan.photo_path).resolve()
    if UPLOADS.resolve() not in path.parents or not path.exists():
        raise HTTPException(404, "No photo")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


# ---- face approvals ----
@router.get("/faces/pending")
def pending_faces(g: Guard = Depends(current_guard), db: Session = Depends(get_db)):
    q = (
        select(FaceProfile, Member)
        .join(Member, Member.id == FaceProfile.member_id)
        .where(FaceProfile.status == "pending")
    )
    q = _building_filter(q, g, Member.building_id)
    rows = db.execute(q.order_by(FaceProfile.created_at)).all()
    return [
        {"member_id": m.id, "name": m.name, "hr_id": m.hr_id, "room_no": m.room_no, "submitted_at": p.created_at}
        for p, m in rows
    ]


@router.get("/faces/{member_id}/photo")
def enrol_photo(member_id: int, g: Guard = Depends(current_guard)):
    path = UPLOADS / "faces" / f"{member_id}.jpg"
    if not path.exists():
        raise HTTPException(404, "No photo")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/faces/{member_id}/{decision}")
def decide_face(member_id: int, decision: Literal["approve", "reject"], g: Guard = Depends(current_guard), db: Session = Depends(get_db)):
    profile = db.scalar(select(FaceProfile).where(FaceProfile.member_id == member_id))
    if profile is None:
        raise HTTPException(404, "No profile")
    profile.status = "approved" if decision == "approve" else "rejected"
    profile.reviewed_by = g.username
    profile.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"member_id": member_id, "status": profile.status}
