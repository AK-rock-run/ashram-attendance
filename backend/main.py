import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import Base, engine

# Importing the routers also loads their tables, so create_all below sees every table.
from backend.core import face_db, models  # noqa: F401
from backend.core.auth import router as auth_router
from backend.core.checkin import router as checkin_router
from backend.core.escalation import start_background_escalation
from backend.core.faces import router as faces_router
from backend.core.guard import router as guard_router
from backend.core.retention import start_background_retention

app = FastAPI()
app.include_router(auth_router)
app.include_router(faces_router)
app.include_router(checkin_router)
app.include_router(guard_router)

Base.metadata.create_all(bind=engine)
start_background_escalation()
start_background_retention()

# Which websites may talk to this backend. Set CORS_ORIGINS in .env (comma separated) when deployed.
origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}
