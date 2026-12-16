## Update – Day 5 (HR-style login)

- Login is now **mobile number + password** (same as the volunteer/HR login). `POST /login` body: `{"mobile": "...", "password": "..."}`.
- All HR calls go through `backend/core/hr_client.py` (`login(mobile, password)`). `HR_MODE=fake` in `backend/.env` (DEV ONLY) uses a fake HR: mobiles 9000000001–9000002000, password `test1234`, every 50th member is "not allotted". Without `HR_MODE=fake` it fails closed (503) until the real HR API is filled into `_real_login`.
- Members are created/updated automatically at login from HR data (name, mobile, room, building matched by building NAME in the `buildings` table).
- The HR password is never stored or logged. Old PIN login is gone (`pin_hash` is now unused/nullable).
- Migration: `python -m backend.migrate_day5` (safe to run twice).
- Login screen shows face status: none/rejected -> link to /enrol, pending -> waiting, approved -> ready.
- Still to do: face matching at scan + automatic IN/OUT, QR carries building id, guard screen + flags escalation, remove/protect open `/register`, real HR API, liveness, deployment.
- Known: a 7-day token means HR changes apply at next login; wrong-password limiter is in memory (resets on restart).
