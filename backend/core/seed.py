"""Creates the tables and made-up test data. Run: python -m core.seed"""
import bcrypt
from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import Building, Member

TEST_PIN = "246810"  # test data only


def main():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Member).limit(1)):
            print("Test data already exists.")
            return
        building = Building(name="Test Building", latitude=0.0, longitude=0.0)
        db.add(building)
        db.flush()
        pin_hash = bcrypt.hashpw(TEST_PIN.encode(), bcrypt.gensalt()).decode()
        db.add_all(
            Member(
                hr_id=f"TEST{n:04d}",
                name=f"Test Member {n}",
                building_id=building.id,
                room_no=str(100 + n % 200),
                pin_hash=pin_hash,
            )
            for n in range(1, 2001)
        )
        db.commit()
        print("Added 2000 test members.")


if __name__ == "__main__":
    main()
