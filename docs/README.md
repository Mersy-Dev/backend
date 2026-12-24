# VerifAI Documentation Index

`PROJECT_BLUEPRINT.md` (repo root) is the high-level source of truth. This `docs/` folder splits it into small, task-sized files so nothing is missed and any task can be picked up independently.

## How to pick up work
1. Open `BACKLOG.md` and choose the next unchecked task (IDs look like `P3-02`).
2. Open the phase file named in the task (`phases/phase-XX-*.md`) and read the task, its files, and its acceptance criteria.
3. Read the linked architecture, security or screen files for that task.
4. Implement it, add tests, and meet the Definition of Done (`workflow/definition-of-done.md`).
5. Tick the task in both the phase file and `BACKLOG.md`, and update "Current status" in `PROJECT_BLUEPRINT.md`.

## Map

| Folder | Contents |
| --- | --- |
| `BACKLOG.md` | Master list of every task with ID, phase, status |
| `DECISIONS.md` | Decisions made and open questions |
| `phases/` | One file per development phase, with tasks, files, acceptance criteria |
| `architecture/` | Backend, frontend, database, API reference, pipeline, ML models |
| `security/` | Security requirements, prompt-injection defence, upload security, security testing |
| `evaluation/` | Datasets, metrics, calibration, usability study |
| `screens/` | One spec per screen (11 screens) |
| `workflow/` | Definition of done, coding conventions, Git workflow, Copilot prompt templates |

## Task ID format
`P<phase>-<nn>` for phase tasks (for example `P4-03`), `SEC-nn` for cross-cutting security tasks, `EV-nn` for evaluation tasks.
