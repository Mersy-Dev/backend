# Copilot Prompt Templates

Always start with: `Read PROJECT_BLUEPRINT.md and docs/README.md first.`

## Implement a task
```
Implement task P3-03 from docs/phases/phase-03-claim-extraction.md.
Follow docs/architecture/backend.md and docs/security/security-requirements.md.
Create or edit only the files listed for this task. Add tests. Do not change unrelated code.
When done, list what you changed and tick the task in the phase file and docs/BACKLOG.md.
```

## Build a screen
```
Build the screen in docs/screens/06-claim-results.md.
Use docs/architecture/frontend.md conventions, types from frontend/types/verification.ts, and services/api.ts for all API calls.
Render all text as plain text. Include loading, empty and error states.
```

## Add an endpoint
```
Add the endpoint described in docs/architecture/api-reference.md (Planned section) for <path>.
Require authentication, enforce ownership (404 for others), validate with Pydantic, add rate limiting if abusable, add tests, update api-reference.md.
```

## Review for security
```
Review the changed files against docs/security/security-requirements.md and docs/security/prompt-injection.md.
List any violations and fix them. Confirm there are tests for each control.
```

## Check for missed work
```
Compare the current code with docs/BACKLOG.md and PROJECT_BLUEPRINT.md section 17.
List tasks marked done that are incomplete, and the next three unchecked tasks in order.
```

## Update documentation
```
Update docs/BACKLOG.md, the relevant phase file, docs/architecture/database.md and docs/architecture/api-reference.md to match the code as it now stands. Do not remove planned items.
```
