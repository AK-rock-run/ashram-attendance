
from backend.database import Base, engine, SessionLocal


def get_db():
    with SessionLocal() as db:
        yield db
