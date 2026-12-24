# Definition of Done

A task is done only when all apply:
- [ ] Behaviour matches the task's acceptance criteria in its phase file.
- [ ] Tests added or updated; `pytest` (backend) and frontend tests pass.
- [ ] Lint and type checks pass (`npm run lint`, `npx tsc --noEmit`).
- [ ] Security rules checked: auth, ownership, validation, no secrets, untrusted text handled as data.
- [ ] No planned feature removed or simplified without a recorded decision in `DECISIONS.md`.
- [ ] Types and schemas in sync (frontend `types/` and backend `schemas.py`).
- [ ] Docs updated: task ticked in the phase file and `BACKLOG.md`; `PROJECT_BLUEPRINT.md` status/checklist updated; `api-reference.md` or `database.md` updated if they changed.
- [ ] Committed with a clear message (`P3-04: claim extraction service`).
