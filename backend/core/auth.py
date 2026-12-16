import os
import re
import threading
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import hr_client
from .db import get_db
from .models import Building, Member

SECRET = os.environ["JWT_SECRET"]
TOKEN_DAYS = 7
FAIL_LIMIT = 10  # wrong passwords per mobile number ...
FAIL_WINDOW = timedelta(minutes=15)  # ... within this time

router = APIRouter()
bearer = HTTPBearer()

# Wrong-password counter, kept in memory (resets when the backend restarts)
_failures: dict[str, list[datetime]] = {}
_lock = threading.Lock()


def _recent_failures(mobile: str, now: datetime) -> list[datetime]:
    recent = [t for t in _failures.get(mobile, []) if now - t < FAIL_WINDOW]
    if recent:
        _failures[mobile] = recent
    else:
        _failures.pop(mobile, None)
    return recent


def normalize_mobile(text: str) -> str:
    digits = re.sub(r"\D", "", text)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10:
        raise HTTPException(400, "Enter a valid 10-digit mobile number")
    return digits


class LoginIn(BaseModel):
    mobile: str = Field(min_length=1, max_length=20)
    password: str = Field(min_length=1, max_length=128)


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    mobile = normalize_mobile(data.mobile)
    now = datetime.now(timezone.utc)
    with _lock:
        if len(_recent_failures(mobile, now)) >= FAIL_LIMIT:
            raise HTTPException(429, "Too many tries. Please try again in a few minutes.")

    try:
        profile = hr_client.login(mobile, data.password)  # the password is never stored or logged
    except hr_client.HrInvalidCredentials:
        with _lock:
            _failures.setdefault(mobile, []).append(now)
        raise HTTPException(401, "Wrong mobile number or password")
    except hr_client.HrNotAllotted:
        raise HTTPException(403, "You do not have a place allotted right now. Please contact the ashram office.")
    except hr_client.HrUnavailable:
        raise HTTPException(503, "The HR system cannot be reached. Please try again later.")

    building = db.scalar(select(Building).where(Building.name == profile.building_name))
    if building is None:
        raise HTTPException(409, "Your building is not set up for attendance yet. Please tell the ashram office.")

    # Keep a copy of the member's HR details, refreshed at every login
    member = db.scalar(select(Member).where(Member.hr_id == profile.hr_id))
    if member is None:
        member = Member(hr_id=profile.hr_id)
        db.add(member)
    other = db.scalar(select(Member).where(Member.mobile == profile.mobile, Member.hr_id != profile.hr_id))
    if other is not None:  # HR gave this number to someone else
        other.mobile = None
        db.flush()
    member.name = profile.name
    member.mobile = profile.mobile
    member.room_no = profile.room_no
    member.building_id = building.id
    db.commit()

    with _lock:
        _failures.pop(mobile, None)
    token = jwt.encode(
        {"sub": str(member.id), "exp": now + timedelta(days=TOKEN_DAYS)},
        SECRET,
        algorithm="HS256",
    )
    return {"token": token}


def current_member(
    cred: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> Member:
    try:
        payload = jwt.decode(cred.credentials, SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please log in again")
    member = db.get(Member, int(payload["sub"]))
    if member is None:
        raise HTTPException(401, "Please log in again")
    return member


@router.get("/me")
def me(member: Member = Depends(current_member), db: Session = Depends(get_db)):
    building = db.get(Building, member.building_id)
    return {
        "hr_id": member.hr_id,
        "name": member.name,
        "room_no": member.room_no,
        "building": building.name if building else None,
    }
