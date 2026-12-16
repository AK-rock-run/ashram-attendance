# Project context (paste this at the start of every new AI chat)

## Your role
You are helping me debug and understand my internship project. I know GitHub but I am new to git.
- Follow the decisions below. Do not change the stack or restructure files unless I ask.
- Explain in simple steps and say which folder to run each command in.
- Ask to see my file before rewriting it. Give small changes, not a new project.

## Project
QR-based IN/OUT attendance for ashramites (about 2000) at the Art of Living ashram, Bangalore.
It replaces a paper register, for stay records and to know who has not returned.
1-month internship, no budget, open-source only. Another person must be able to take it over.

## Decisions
- React (Vite) frontend, FastAPI backend, PostgreSQL with SQLAlchemy.
- Windows. Database driver is pg8000 (Windows blocked the psycopg binary). Do not switch.
- One database setup only: backend/database.py.
- Login: HR ID + PIN. Members will come from the central HR API (not available yet, use test data).
- Face: 3 enrol photos saved once (consent first) and approved by a guard; each scan is compared on the
  SERVER with the member's own face numbers (1-to-1, never download everyone's data to a phone).
  YuNet + SFace (OpenCV Zoo). Low score goes to the guard, never auto-reject.
- Scan page opens from a building QR on the member's own phone (web, HTTPS). The server decides IN or OUT
  from the member's last scan; a repeated direction is flagged.
- Location: building level only. Weak or outside location is flagged.
- Times come from the server. Guard handles flags, then building in-charge, then security head.
- People scan at the building. The day's first OUT and latest IN matter; save every scan.

## Layout and commands (run from the project root)
- backend/main.py (also has /scan), database.py, models.py (old registrations table), requirements.txt, .env
- backend/core/ : auth.py, models.py (buildings, members, scans, flags), db.py, seed.py,
  face_db.py (face_profiles table), face_engine.py (YuNet + SFace), faces.py (/face/* endpoints)
- backend/download_models.py, face_selftest.py, ml_files/ (model files, not in Git)
- frontend/src/ : App.jsx (registration form, /register), Login.jsx (/), Enrol.jsx (/enrol)
- Activate venv: backend\venv\Scripts\activate
- Backend:  fastapi dev backend/main.py   (API test page: http://127.0.0.1:8000/docs)
- Test data: python -m backend.core.seed   (TEST0001 to TEST2000, PIN 246810)
- Face models: python backend/download_models.py   (once)
- Guard approval of photos for now: header X-Admin-Key = ADMIN_KEY from .env (temporary, until guard accounts exist)
- Frontend: cd frontend, then npm run dev   (http://localhost:5173)

## Git rules
Branch from dev (feature/...), commit small, pull request into dev. main only at handover.
Never commit .env, venv, node_modules, photos or real member data. No git push --force.

## Never share with an AI chat
Passwords, .env contents, tokens, real member names, phone numbers or face photos.

## Status (update every evening)
Done: setup, GitHub repo, database connection, registration form, login API (/login, /me).
Done: /scan with GPS radius check, flags for outside area, weak GPS, repeated IN/OUT.
Today (day 4): enrol page (consent, 3 photos), /face/enroll, /face/status, temporary guard approval.
Problems now: none.

## Remaining work
1. (done in code, to test with real face) Profile photo: camera, consent tick, approval
2. Face matching on the server at scan time (needs approved profile); pending becomes ok only after it
3. QR code that opens the scan page for a building
4. Scan page: camera + location, server decides IN or OUT, shows result
5. Not-returned night report
6. Guard screen, escalation, roles
7. Close or protect the open /register endpoint
8. HR API (or file import if not available)
9. Liveness check, auto-delete old photos
10. Deploy on an ashram server with HTTPS
11. Testing with real users, one-building trial
12. README, guard guide, handover, tag v1.0

- Windows blocks .exe launchers (Application Control). Never use fastapi.exe, uvicorn.exe or a bare pip.
- Start backend: python run_backend.py (or python run_backend.py noreload). Install: python -m pip install ...