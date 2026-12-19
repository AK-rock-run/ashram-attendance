from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from typing import Literal
from backend.core.models import Scan
from backend.core.auth import current_member

from backend.database import engine, Base, SessionLocal
from backend import models

from backend.core import models as auth_models
from backend.core.auth import router as auth_router 
from backend.core import face_db
from backend.core.faces import router as faces_router

from math import radians, sin, cos, sqrt, atan2
from backend.core.models import Scan, Flag, Building
from backend.core.checkin import router as checkin_router 
from backend.core.guard import router as guard_router

app = FastAPI()
app.include_router(auth_router)
app.include_router(faces_router)
app.include_router(checkin_router)
app.include_router(guard_router)

# Create database tables
Base.metadata.create_all(bind=engine)

# Allow frontend to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registration data format
class RegistrationCreate(BaseModel):
    name: str
    phone: str
    userType: str
    building: str
    room: str
    stayStart: str
    stayEnd: str
class ScanCreate(BaseModel):
    direction: Literal["IN", "OUT"]
    latitude: float | None = None
    longitude: float | None = None
    accuracy_m: float | None = None

# Database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/health")
def health():
    return {"status": "ok"}

# Save registration in PostgreSQL
@app.post("/register")
def register(user: RegistrationCreate, db: Session = Depends(get_db)):
    new_user = models.Registration(**user.model_dump())

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "Registration saved successfully",
        "id": new_user.id,
        "name": new_user.name
    }

def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371000  # metres

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    return earth_radius * 2 * atan2(sqrt(a), sqrt(1 - a))


@app.post("/scan")
def create_scan(
    data: ScanCreate,
    db: Session = Depends(get_db),
    member=Depends(current_member),
):
    building = db.get(Building, member.building_id)

    if building is None:
        raise HTTPException(404, "Assigned building not found")

    reasons = []
    distance = None

    # Repeated direction check: IN after IN, or OUT after OUT
    last_scan = db.scalar(
        select(Scan)
        .where(Scan.member_id == member.id)
        .order_by(Scan.scanned_at.desc(), Scan.id.desc())
        .limit(1)
    )
    if last_scan and last_scan.direction == data.direction:
        reasons.append(f"Repeated {data.direction}")

    # Check whether location is available
    if data.latitude is None or data.longitude is None:
        reasons.append("Location unavailable")

    elif not (-90 <= data.latitude <= 90 and
              -180 <= data.longitude <= 180):
        reasons.append("Invalid GPS coordinates")

    else:
        distance = calculate_distance(
            building.latitude,
            building.longitude,
            data.latitude,
            data.longitude,
        )

        if distance > building.radius_m:
            reasons.append("Outside assigned building")

    # Check GPS accuracy
    if data.accuracy_m is None:
        reasons.append("GPS accuracy unavailable")
    elif data.accuracy_m < 0 or data.accuracy_m > 100:
        reasons.append("Weak GPS accuracy")

    # Save every scan, even when flagged
    status = "flagged" if reasons else "pending"

    new_scan = Scan(
        member_id=member.id,
        building_id=member.building_id,
        direction=data.direction,
        latitude=data.latitude,
        longitude=data.longitude,
        accuracy_m=data.accuracy_m,
        status=status,
    )

    db.add(new_scan)
    db.flush()

    # Automatically create a guard flag
    if reasons:
        new_flag = Flag(
            member_id=member.id,
            scan_id=new_scan.id,
            reason="; ".join(reasons),
            level=1,
            status="open",
        )
        db.add(new_flag)

    db.commit()
    db.refresh(new_scan)

    return {
        "message": "Scan recorded successfully",
        "scan_id": new_scan.id,
        "direction": new_scan.direction,
        "scanned_at": new_scan.scanned_at,
        "status": new_scan.status,
        "distance_m": round(distance, 2) if distance is not None else None,
        "flags": reasons,
    }