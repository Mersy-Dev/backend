# Frontend Architecture

## Stack
Next.js App Router, React, TypeScript (strict), Tailwind CSS.

## Structure
```
frontend/
  app/            route groups: (public)/ and (app)/; App Router endpoints in api/
  components/     AuthProvider, AuthenticatedShell, Navbar, Sidebar, ClaimsResults, ClaimCard, EvidenceCard, ReferenceCard, ProcessingSteps, ResultsSummary, Skeletons, StatusBadge, ErrorBanner, EmptyState, ...
  hooks/          useResultsData for session, claim, evidence, and reference polling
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
- After completion, load `GET /verification/{id}/claims` and `GET /verification/{id}/evidence` through `services/api.ts`. Keep checkworthy claims separate from not-checked sentences and display the backend skip reason in plain language. Results use ten-claim pagination, summary/filter counts derived from API data, and one claim-owned evidence block; polling preserves the selected page and expanded-card state.
- Both `/verify` opt-ins are separate and unchecked by default. The source-search notice describes claim-derived search phrases, OpenAlex semantic queries, possible DOI enrichment, third-party logs and limits. The reference-check notice describes the per-citation metadata sent to Crossref/OpenAlex, the 30-reference and 10-submission limits, possible third-party logs, and what is not sent. `/profile` repeats both disclosures and clarifies that deleting VerifAI data cannot remove copies in external service logs.
- Results show a real retrieval step or `Skipped: external search was not requested`, per-claim search statuses, and evidence cards inside the owning claim. Search progress uses real claim counts; loading skeletons appear only during actual requests and respect reduced-motion preferences. Label scores as `Topic match: High/Medium/Low` using draft thresholds, and explain that topic overlap does not establish a claim/evidence relationship. Show qualitative source notes without internal missing-type or citation-count flags. Evidence text is plain text; only HTTP(S) links are rendered, with `noopener noreferrer`.
- Each checkworthy `ClaimCard` builds a manual Google Scholar URL in the browser from the claim text after citation-marker removal and 200-character truncation. URL-encode the text and use `target="_blank"` with `rel="noopener noreferrer"`; do not query or scrape Google or send it data. Skipped claims have no Scholar link.
- Reference checks are submitted as `check_references` (default `false`), independently of `search_external_sources`. Add the non-secret `refs=1` results hint only when selected. Read reference response types from `backend/app/schemas.py`; call `GET /verification/{id}/references` only through `services/api.ts`.
- The claims response includes `claim_citations`; when no reference-list entries are returned, use those existing markers to explain whether citations in claims could not be checked. Do not infer citations from missing reference records.
- Poll references independently every two seconds. Continue while reference checking is pending/processing and while the session is still extracting local references; stop on `done`/`failed`, after local processing completes without opt-in, or at the existing two-minute/four-minute page cap. A slow reference request must not delay claim/evidence state updates.
- Step 3 remains labeled as coming in a later phase. Step 4 is the reference-check status; it reports only the backend state and never fabricated progress.
- `ReferenceCard` renders citation and record text as plain text. Show the five field comparisons without numeric similarity values; don't expose a found record for not-located entries except the title/year for a different-work DOI. DOI links require validation and all other links must use HTTP(S) with `noopener noreferrer`.
- Original text, claim cards, and the not-checked list use keyboard-operable controls with `aria-expanded`; announce processing updates politely and render submitted/claim text as plain text.
