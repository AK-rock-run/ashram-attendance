"""Delete one person's face data (when they leave, or ask for it). Scan records stay, photos go.

    python -m backend.delete_member_face <hr_id>
"""
import sys
from pathlib import Path

from sqlalchemy import select

from backend.core.db import SessionLocal
from backend.core.face_db import FaceProfile
from backend.core.models import Member, Scan

UPLOADS = Path(__file__).resolve().parent / "uploads"

if len(sys.argv) != 2:
    sys.exit(__doc__)
with SessionLocal() as db:
    m = db.scalar(select(Member).where(Member.hr_id == sys.argv[1]))
    if m is None:
        sys.exit("No such member")
    files = 0
    profile = db.scalar(select(FaceProfile).where(FaceProfile.member_id == m.id))
    if profile:
        (UPLOADS / "faces" / f"{m.id}.jpg").unlink(missing_ok=True)
        db.delete(profile)
        files += 1
    for s in db.scalars(select(Scan).where(Scan.member_id == m.id, Scan.photo_path.is_not(None))):
        (UPLOADS / s.photo_path).unlink(missing_ok=True)
        s.photo_path = None
        files += 1
    db.commit()
    print(f"Deleted face data and photos for {m.hr_id} ({files} item(s)).")
