import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import Member

SECRET = os.environ["JWT_SECRET"]
MAX_ATTEMPTS = 5
LOCK_MINUTES = 15

router = APIRouter()
bearer = HTTPBearer()


class LoginIn(BaseModel):
    hr_id: str = Field(min_length=1, max_length=30)
    pin: str = Field(min_length=4, max_length=12)


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    member = db.scalar(
        select(Member)
        .where(Member.hr_id == data.hr_id.strip().upper())
        .with_for_update()
    )
    wrong = HTTPException(401, "Wrong ID or PIN")
    if member is None:
        raise wrong

    if member.locked_until and member.locked_until > now:
        raise HTTPException(429, "Too many tries. Try again later.")

    if not bcrypt.checkpw(data.pin.encode(), member.pin_hash.encode()):
        member.failed_attempts += 1
        if member.failed_attempts >= MAX_ATTEMPTS:
            member.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            member.failed_attempts = 0
        db.commit()
        raise wrong

    member.failed_attempts = 0
    member.locked_until = None
    db.commit()
    token = jwt.encode(
        {"sub": str(member.id), "exp": now + timedelta(days=30)},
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
def me(member: Member = Depends(current_member)):
    return {"hr_id": member.hr_id, "name": member.name, "room_no": member.room_no}
