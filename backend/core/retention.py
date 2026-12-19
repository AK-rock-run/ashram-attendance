"""Deletes old scan photos. Only photos of flagged scans are ever kept (so a guard can look at them).

After SCAN_PHOTO_DAYS days (default 30, set in .env) the picture file is deleted and the
scan record keeps everything else (time, IN/OUT, flags). Runs once an hour.
"""
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from .db import SessionLocal
from .models import Scan

log = logging.getLogger("retention")
UPLOADS = Path(__file__).resolve().parents[1] / "uploads"
_started = False


def photo_days() -> int:
    try:
        return max(1, int(os.environ.get("SCAN_PHOTO_DAYS", "30")))
    except ValueError:
        return 30


def purge_old_scan_photos(db, now: datetime | None = None, days: int | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days or photo_days())
    removed = 0
    for scan in db.scalars(select(Scan).where(Scan.photo_path.is_not(None), Scan.scanned_at < cutoff)):
        path = (UPLOADS / scan.photo_path).resolve()
        if UPLOADS.resolve() in path.parents:  # never delete outside the uploads folder
            path.unlink(missing_ok=True)
        scan.photo_path = None
        removed += 1
    if removed:
        db.commit()
    return removed


def _loop():
    while True:
        try:
            with SessionLocal() as db:
                n = purge_old_scan_photos(db)
                if n:
                    log.warning("Deleted %s old scan photo(s)", n)
        except Exception:
            log.exception("Photo clean-up failed")
        time.sleep(3600)


def start_background_retention():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_loop, name="retention", daemon=True).start()
