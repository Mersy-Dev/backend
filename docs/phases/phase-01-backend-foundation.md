# Phase 1: Backend Foundation (DONE)

**Goal:** A secure API with accounts and verification-session storage.

## Delivered
- [x] P1-01 FastAPI app, `config.py`, `db.py` (SQLAlchemy, SQLite default)
- [x] P1-02 `User` model, Argon2 hashing, JWT creation/decoding, `deps.current_user`, `require_role`
- [x] P1-03 `VerificationSession` model; endpoints submit, history, get, delete
- [x] P1-04 Ownership checks (404 for others' data), slowapi rate limits, security headers, CORS restriction, control-character sanitising
- [x] P1-05 `DELETE /api/auth/me` cascades to all user data
- [x] P1-06 10 tests in `backend/tests/test_api.py`

## Files
`backend/app/{main,config,db,models,schemas,security,deps,limiter}.py`, `backend/app/routers/{auth,verification}.py`, `backend/tests/test_api.py`

## Known limitations carried forward
- Tables are auto-created on startup; replace with Alembic (SEC-03).
- Submitted sessions stay `pending`; nothing processes them yet (Phase 3).
- No profile update or change-password endpoint (SEC-01).
- No audit logging (SEC-02).
