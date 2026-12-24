# Frontend Architecture

## Stack
Next.js App Router, React, TypeScript (strict), Tailwind CSS.

## Structure
```
frontend/
  app/            route groups: (public)/ and (app)/; App Router endpoints in api/
  components/     AuthProvider, AuthenticatedShell, Navbar, Sidebar, ClaimCard, EvidenceCard, ProcessingSteps, StatusBadge, ErrorBanner, EmptyState, ...
  services/api.ts all backend calls
  types/verification.ts  types mirroring backend schemas
```

## Rules
- Components call backend functions only through `services/api.ts`, which calls same-origin Next.js routes.
- Types must match `backend/app/schemas.py`; change both together.
- Configure the server-only backend URL as `BACKEND_URL`; never expose it through a `NEXT_PUBLIC_` variable.
- The browser calls `/api/proxy/...` for backend endpoints. Next.js route handlers proxy only `auth/` and `verification/`, read the `verifai_token` cookie, and add the bearer authorization header server-side.
- Login uses `/api/session/login`; its route handler stores the JWT in an httpOnly, SameSite=Lax cookie. The browser receives only `{ ok: true }`, never the token. Logout clears the cookie.
- Successful account deletion through `/api/proxy/auth/me` also clears the token cookie; the profile page clears the in-memory user state before returning home.
- The auth provider holds the user (not the token); Next.js 16 `proxy.ts` checks cookie presence for fast route redirects, while the backend validates the JWT. A 401 clears the cookie and auth state.
- Keep public routes (`/`, `/login`, `/register`) in the public route group and authenticated routes (`/dashboard`, `/verify`, `/results/*`, `/history`, `/profile`) under the authenticated layout with Navbar and Sidebar.
- Use a shared `StatusBadge` for session states (Pending, Processing, Completed, Failed); always include a text label so colour is not the only signal.
- Use shared Tailwind component classes for buttons, inputs and cards. Navigation and forms must remain keyboard accessible, responsive and visibly focused.
- State-changing handlers require JSON when a body exists and reject a present `Origin` that does not match the site origin.
- Backend connection failures are mapped to a friendly unavailable message; UI error states never render exception details or stack traces.
- Forward the client IP in `X-Forwarded-For`. Before deployment, configure the backend to trust this header only from the Next.js proxy (SEC-07).
- Render all submitted and source text as plain text; never as HTML.
- Confirmation dialogs are built in-page, not `window.confirm`.
- Status colours: Supported green, Contradicted red, Insufficient amber; Matched green, Partially matched amber, Not located grey. Colour is never the only indicator (add text and icon).
- Accessibility: labels, focus order, contrast, keyboard operation.
- Long operations poll `GET /verification/{id}` every 2 seconds. Processing results also poll claims and, when search is requested, evidence every 2 seconds so completed claims display evidence while other claims are queued or retrieving. Stop on `completed`/`failed`; use a two-minute cap normally and four minutes when source search was requested.
- After completion, load `GET /verification/{id}/claims` and `GET /verification/{id}/evidence` through `services/api.ts`. Keep checkworthy claims separate from not-checked sentences and display the backend skip reason in plain language.
- The `/verify` source-search checkbox is unchecked by default. Its notice explains that short claim-derived phrases are sent to external sources and that OpenAlex may additionally receive a full claim sentence for semantic search; validated DOIs from returned records may be sent for abstract enrichment. It also explains the third-party services and their logs and the per-user/per-submission limits. The profile repeats those facts and clarifies that deleting VerifAI data cannot remove copies in external service logs.
- Results show a real retrieval step or `Skipped: external search was not requested`, per-claim search statuses, and collapsible evidence cards. Label scores as `Topic match: High/Medium/Low` using draft thresholds, and explain that topic overlap does not establish support or contradiction. Show qualitative source notes without internal missing-type or citation-count flags. Evidence text is plain text; only HTTP(S) links are rendered, with `noopener noreferrer`.
- Each checkworthy `ClaimCard` builds a manual Google Scholar URL in the browser from the claim text after citation-marker removal and 200-character truncation. URL-encode the text and use `target="_blank"` with `rel="noopener noreferrer"`; do not query or scrape Google or send it data. Skipped claims have no Scholar link.
- Steps 3 and 4 remain labeled as coming in a later phase. Do not display verification outcomes before Phase 5 is implemented.
- Claim source/context details and the not-checked list use keyboard-operable controls with `aria-expanded`; announce processing updates politely and render submitted/claim text as plain text.
