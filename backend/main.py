
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import engine, Base, SessionLocal
from backend import models

from backend.core import models as auth_models
from backend.core.auth import router as auth_router

app = FastAPI()
app.include_router(auth_router)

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
