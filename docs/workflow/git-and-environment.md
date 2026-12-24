# Git and Environment Setup

## First-time Git
```powershell
cd verifai
git init
git add .
git commit -m "Phase 1: backend foundation and project docs"
```

## Backend
```powershell
cd backend
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3.13 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Generate a local secret with: & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Alembic database migrations
The backend requires the database's Alembic revision to match the migration
head before startup. It never creates or upgrades tables automatically.
`alembic.ini` contains no database URL; `migrations/env.py` reads it from
`app.config.settings`. Run all commands from `backend/`, with the backend
stopped. Do not use `stamp` unless the existing schema has been verified to
match the complete baseline.

```powershell
# New database (creates the schema and records the baseline revision).
& .\.venv\Scripts\python.exe -m alembic -c .\alembic.ini upgrade head
```

For an existing database whose tables and columns already exactly match the
baseline, stop the backend, make a backup, then stamp it. Stamping records a
revision only; it does not modify or validate the schema.

```powershell
if (Test-Path .\dev.db.before-alembic.bak) { throw "Backup already exists; choose a new backup name." }
Copy-Item -LiteralPath .\dev.db -Destination .\dev.db.before-alembic.bak
& .\.venv\Scripts\python.exe -m alembic -c .\alembic.ini stamp head
```

For each future model/schema change, generate a migration after the current
database is at head, review the generated operations, and commit the migration
with the model change:

```powershell
& .\.venv\Scripts\python.exe -m alembic -c .\alembic.ini revision --autogenerate -m "describe schema change"
& .\.venv\Scripts\python.exe -m alembic -c .\alembic.ini upgrade head
```

To reverse the most recent revision, back up first and review its `downgrade`
function before running:

```powershell
& .\.venv\Scripts\python.exe -m alembic -c .\alembic.ini downgrade -1
```

The dev-only `scripts/add_missing_columns.py` and
`scripts/reset_evidence_table.py` are deprecated stopgaps. Do not use them in
place of a migration or against production/real user data.

## Frontend
```powershell
cd frontend
# .env.local: BACKEND_URL=http://localhost:8000 (server-only; do not use NEXT_PUBLIC_)
npm install
npm run dev
```

## Ports
Backend 8000 (docs at `/docs`), frontend 3000. The browser calls same-origin Next.js route handlers; those handlers proxy requests to `BACKEND_URL`.

## Troubleshooting
- Squiggles in VS Code: select the interpreter inside `backend\.venv`.
- PowerShell blocks activation: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- Frontend cannot reach API: check that the backend is running and `BACKEND_URL` in `frontend/.env.local` points to it.
- If startup reports an unversioned or outdated database, stop the backend and
  follow the migration procedure above. Do not stamp an outdated schema.
