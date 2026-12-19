"""Create (or reset) a guard login.  The password is typed here, never put on the command line.

    python -m backend.create_guard <username> "<Full name>" <guard|incharge|security> [building id]
"""
import getpass
import sys

import bcrypt
from sqlalchemy import select

from backend.core.db import Base, SessionLocal, engine
from backend.core.guard import ROLE_LEVEL, Guard

if len(sys.argv) < 4 or sys.argv[3] not in ROLE_LEVEL:
    sys.exit(__doc__)
username, name, role = sys.argv[1].strip().lower(), sys.argv[2], sys.argv[3]
building_id = int(sys.argv[4]) if len(sys.argv) > 4 else None
password = getpass.getpass("Password (min 8 characters): ")
if len(password) < 8 or password != getpass.getpass("Type it again: "):
    sys.exit("Passwords too short or not the same.")

Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    g = db.scalar(select(Guard).where(Guard.username == username))
    if g is None:
        g = Guard(username=username)
        db.add(g)
    g.name, g.role, g.building_id, g.active = name, role, building_id, True
    g.password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    db.commit()
    print(f"Saved {role} login '{username}'.")
