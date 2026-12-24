# Screen 2: Dashboard
**Route:** `/dashboard` (protected) **Tasks:** P2-08, P7-06
**Components:** New verification button; stat cards (Total verifications, Supported claims, Contradicted claims, Unverified claims); recent activity list; link to history; profile link; short "how it works" panel.
**Data:** `GET /verification/history` now; `GET /dashboard/stats` from Phase 7.
**States:** empty state for new users with a call to action; loading skeleton; error banner.
**Acceptance:** counts match database; recent list shows latest 5 sessions.
