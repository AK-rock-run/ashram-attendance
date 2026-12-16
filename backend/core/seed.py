"""Creates the tables and the test building. Run: python -m backend.core.seed
Test members are no longer created here: they come from the fake HR when they log in."""
from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import Building


def main():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Building).where(Building.name == "Test Building")):
            print("Test building already exists.")
            return
        db.add(Building(name="Test Building", latitude=0.0, longitude=0.0))
        db.commit()
        print("Added Test Building (set its real latitude and longitude before the pilot).")


if __name__ == "__main__":
    main()
