# Phase 2: Frontend Foundation

**Goal:** A working Next.js app where a student can register, log in, submit text, see history, and manage their profile, all against the existing API.

**Prerequisites:** Backend running at `http://localhost:8000`; Node 20+; `frontend/` created with `create-next-app` (TypeScript, Tailwind, App Router).

## Tasks

### [x] P2-01 Environment and cleanup
- Create `frontend/.env.local` with server-only `BACKEND_URL=http://localhost:8000`.
- Remove default Next.js sample content; set app metadata (title "VerifAI").
- Add `frontend/.env.local` to `.gitignore` if not already covered.
- **Done when:** `npm run dev` shows a blank VerifAI shell.

### [x] P2-02 Shared types and API client
- `types/verification.ts`: `User`, `TokenOut`, `SessionOut`, `SessionDetailOut`, `SubmissionIn` mirroring `backend/app/schemas.py`.
- `services/api.ts`: typed functions for the implemented endpoints (`register`, `login`, `getMe`, `deleteAccount`, `submitVerification`, `getHistory`, `getSession`, `deleteSession`). Calls same-origin Next.js routes; central handling maps 401 to an unauthorized error, 422 to field errors, and 429 to a "slow down" message.
- **Done when:** each function is typed and used by at least one page.

### [x] P2-03 Auth state and route protection
- Auth context/provider holding the user (never the token); `login`, `logout`, `refreshUser`.
- Protect `/dashboard`, `/verify`, `/results/*`, `/history`, `/profile`: redirect to `/login` if unauthenticated; redirect logged-in users away from `/login` and `/register`.
- Next.js route handlers store the JWT in an httpOnly cookie and proxy browser API calls; the browser never receives the token.
- **Done when:** visiting `/dashboard` logged out redirects to `/login`.

### [x] P2-04 Layout
- `components/Navbar.tsx` (logo, links, logout), `components/Sidebar.tsx` (Dashboard, New verification, History, Profile).
- Responsive, keyboard-accessible authenticated layout wraps `/dashboard`, `/verify`, `/results/*`, `/history`, and `/profile`; public layout wraps `/`, `/login`, and `/register`.

### [x] P2-05 Landing page: see `screens/01-landing.md`
- Logged-in and logged-out actions follow auth state; planned verification features are identified honestly.
### [x] P2-06 Register page: see `screens/12-auth-screens.md` and `architecture/frontend.md`
- Full name (2-200), email, password (10-128), strength hint and show/hide toggle; client validation and field errors from 422. Show generic conflict and friendly 429 messages. On success go to login with a success notice.
### [x] P2-07 Login page
- Email and password with correct autocomplete; generic 401 and friendly 429 messages. On success use the httpOnly cookie established by `/api/session/login` and go to `/dashboard`.
### [x] P2-08 Dashboard: see `screens/02-dashboard.md`
- Phase 2 shows total sessions from `history`; claim counts show 0 until Phase 7 (P7-06).
### [x] P2-09 Submission page: see `screens/03-submission.md`
- Text area (20 to 20,000 characters with live counter), optional title, subject dropdown, paste and clear buttons, submit. After submit, go to `/results/[id]`.
### [x] P2-10 History page: see `screens/10-history.md`
- List sessions with title, subject, status badge, date; delete action with in-page confirmation (not `window.confirm`).
### [x] P2-11 Profile page: see `screens/11-profile.md`
- Read-only name, email and role; privacy details; account deletion with typed confirmation. Profile and password editing arrive with SEC-01.
### [x] P2-12 Error, loading and empty states
- Loading skeletons, reusable error and empty states, friendly backend-unavailable message, and 404/error boundaries.
### [x] P2-13 Frontend tests
- Vitest and React Testing Library cover the API client, proxy and session routes, request security, auth redirects, shared UI controls, results text rendering, and submission length validation.
- **Done when:** `npm test`, `npx tsc --noEmit`, and `npm run lint` pass.

### SEC-07 Backend: trust X-Forwarded-For from the Next.js proxy so rate limits are per client IP (before deployment)
- Add backend support to trust forwarded client IPs only from the Next.js proxy. Do not enable trust for arbitrary clients.
- **Not implemented in P2-03; required before deployment.**

## Acceptance criteria for the phase
- A new user can register, log in, submit text, see it in history, open it, delete it, and delete their account.
- No browser `fetch` calls outside `services/api.ts`; server-side proxy route handlers may call the backend.
- No `dangerouslySetInnerHTML`.
- Lint and type-check pass (`npm run lint`, `npx tsc --noEmit`).
