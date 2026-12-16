"""One-time database update for the HR login. Safe to run more than once.
Run from the project root:  python -m backend.migrate_day5
"""
from sqlalchemy import text

from backend.database import engine

STATEMENTS = [
    "ALTER TABLE members ADD COLUMN IF NOT EXISTS mobile VARCHAR(15)",
    "ALTER TABLE members ALTER COLUMN pin_hash DROP NOT NULL",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_members_mobile ON members (mobile)",
]

with engine.begin() as conn:
    for sql in STATEMENTS:
        conn.execute(text(sql))
        print("OK:", sql)
