# Coding Conventions

## Python
- Python 3.11+ type hints everywhere; Pydantic v2; SQLAlchemy 2.0 style (`Mapped`, `select`).
- Routers thin, services hold logic, pure functions where possible.
- Name files and functions in `snake_case`; classes `PascalCase`.
- Pin dependency versions; add new ones to `requirements.txt`.
- Tests in `backend/tests/`, named `test_<area>.py`; mock external HTTP and heavy models.

## TypeScript / React
- Strict TypeScript; no `any` unless justified.
- Function components; hooks; `PascalCase` component files, `camelCase` functions.
- All backend calls through `services/api.ts`.
- Tailwind utility classes; shared components in `components/`.

## Git
- Branch per task: `feature/p3-04-claim-extraction`.
- Small commits; message starts with the task ID.
- Never commit `.env`, `.venv`, `node_modules`, `*.db`, model weights or datasets.
- `main` stays green (tests pass).

## Documentation
Update docs in the same commit as the code.
