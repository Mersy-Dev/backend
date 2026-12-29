# Master Backlog

Legend: `[x]` done, `[ ]` not started, `[~]` in progress. Details of each task are in the phase file.

## Phase 1: Backend foundation (`phases/phase-01-backend-foundation.md`)
- [x] P1-01 FastAPI app, config, DB layer
- [x] P1-02 User model, Argon2, JWT auth
- [x] P1-03 Verification session model and endpoints
- [x] P1-04 Ownership checks, rate limits, security headers, sanitising
- [x] P1-05 Account deletion cascade
- [x] P1-06 Test suite (10 tests)

## Phase 2: Frontend foundation (`phases/phase-02-frontend-foundation.md`)
- [x] P2-01 Environment and project cleanup
- [x] P2-02 Shared types and `services/api.ts`
- [x] P2-03 Auth state and route protection
- [x] P2-04 Layout: Navbar and Sidebar
- [x] P2-05 Landing page
- [x] P2-06 Register page
- [x] P2-07 Login page
- [x] P2-08 Dashboard (static counts first)
- [x] P2-09 Submission page
- [x] P2-10 History page
- [x] P2-11 Profile page (incl. account deletion)
- [x] P2-12 Error, loading and empty states
- [x] P2-13 Frontend tests

## Phase 3: Claim extraction (`phases/phase-03-claim-extraction.md`)
- [x] P3-01 Install spaCy and model
- [x] P3-02 `Claim` model and schemas
- [x] P3-03 Sentence segmentation and claim filtering
- [x] P3-04 Claim extraction service
- [x] P3-05 Background processing after submit
- [x] P3-06 Status transitions and failure handling
- [x] P3-07 Claims endpoint
- [x] P3-08 Tests and extraction quality check (quality assessment in Phase 8)
- [x] P3-09 Frontend: processing and claim list screen
- [x] P3-10 Capture in-text citation markers per claim (backend done)
- [x] P3-11 Claim extraction merges a pasted title into the first claim (example: 'Concept of Information Retrieval Information Retrieval (IR) is described...'): detect and drop a title line before sentence splitting

## Phase 4: Evidence retrieval (`phases/phase-04-evidence-retrieval.md`)
- [x] P4-01 `EvidenceSource` model
- [x] P4-02 Crossref client
- [x] P4-03 OpenAlex client
- [x] P4-04 Semantic Scholar client (search, optional key header, request throttle)
- [x] P4-05 Europe PMC client and biomedical routing heuristic
- [x] Merging duplicates across sources
- [x] P4-06 Query builder (claim to search query)
- [x] P4-07 Passage extraction from abstracts and text
- [x] P4-08 Embedding model wrapper (fixed revision, lazy load, offline path)
- [x] P4-09 In-memory similarity ranking (no persistent vector store)
- [x] P4-10 Passage ranking (draft weights and threshold; evaluate in Phase 8)
- [x] P4-11 Source credibility scoring (heuristic; evaluate in Phase 8)
- [x] P4-12 In-memory TTL/LRU cache for source searches
- [x] P4-13 Tests (mocked APIs and opt-in orchestration); probe built, formal known-claim Precision@5 evaluation in Phase 8
- [x] P4-14 Frontend: live retrieval progress, per-claim statuses, and ranked evidence cards
- [x] P4-15 Privacy notice for third-party queries: unchecked opt-in on `/verify`, matching privacy details on `/profile`
- [ ] P4-16 Neutral query variant for counter-evidence: derive a query that drops the claimed subject or value (for example "who introduced the term artificial intelligence") and search it alongside the claim-based query, to reduce confirmation bias in retrieval
- [ ] P4-17 Optional cross-encoder re-ranker if the probe or Phase 8 shows ranking is the bottleneck
- [x] P4-18 Time and cost per claim measurement (sequential and parallel probe timings, source breakdown, prefilter counts, and OpenAlex cost)
- [ ] P4-19 Full-text passage sources: Semantic Scholar snippets are gated off by default and parked pending live response-shape validation; CORE remains not started
- [ ] P4-20 Resolve the cited paper from citation hints (not started)
- [ ] P4-21 Deferred retrieval follow-up (deferred backlog)
- [ ] P4-22 Deferred retrieval follow-up (deferred backlog)
- [ ] P4-23 Rank-fusion or cross-encoder validation follow-up (deferred backlog)
- [ ] P4-24 Let the student choose which claims to search (backend change)
- [x] P4-25 Results page: claim-owned evidence, summary filters, pagination, and honest loading states

## Phase 5: NLI verification (`phases/phase-05-nli-verification.md`)
- [x] P5-01 NLI model wrapper
- [ ] P5-02 `VerificationResult` model
- [ ] P5-03 Claim-evidence scoring
- [ ] P5-04 Aggregation across evidence
- [ ] P5-05 Abstention rules
- [ ] P5-06 Explanation generation
- [ ] P5-07 Output validation (allowed labels only)
- [ ] P5-08 Results endpoint
- [ ] P5-09 Tests
- [ ] P5-10 Frontend: claim results and evidence examination

## Phase 6: Reference verification (`phases/phase-06-reference-verification.md`)
- [x] P6-01 `AcademicReference` model (backend)
- [x] P6-02 Citation extraction from text (backend)
- [x] P6-03 Citation parsing (author, title, year, DOI) (backend)
- [x] P6-04 DOI lookup (backend)
- [x] P6-05 Bibliographic search and fuzzy matching (backend)
- [x] P6-06 Match classification (backend)
- [x] P6-07 References endpoint (backend)
- [x] P6-08 Tests (backend)
- [x] P6-09 Frontend: reference validation screen
- [ ] P6-10 URL liveness check: not started; needs SSRF-safe design (block private and loopback addresses, redirects, size and time limits)

## Phase 7: Reports and history (`phases/phase-07-reports-history.md`)
- [ ] P7-01 `Report` model
- [ ] P7-02 Report generator
- [ ] P7-03 Report endpoint and download
- [ ] P7-04 History search and filter
- [ ] P7-05 Session comparison
- [ ] P7-06 Dashboard real statistics
- [ ] P7-07 Frontend: report view, download/print
- [ ] P7-08 Tests

## Phase 8: Evaluation and security testing (`phases/phase-08-evaluation-security-testing.md`)
- [ ] P8-01 Build evaluation dataset
- [ ] P8-02 Claim verification metrics
- [ ] P8-03 Retrieval metrics
- [ ] P8-04 Calibration study
- [ ] P8-05 Abstention evaluation
- [ ] P8-06 Usability study (SUS)
- [ ] P8-07 Security test suite
- [ ] P8-08 Results write-up and limitations

## Cross-cutting security (`security/`)
- [ ] SEC-01 Profile update and change-password endpoints
- [ ] SEC-02 Audit logging
- [x] SEC-03 Alembic migrations (baseline, startup revision gate, and migration workflow; completed before Phase 5)
- [ ] SEC-04 Secure upload pipeline (deferred)
- [ ] SEC-05 Production hardening (HTTPS, secrets, headers)
- [ ] SEC-06 Data retention policy and deletion tooling
- [ ] SEC-07 Backend: trust X-Forwarded-For from the Next.js proxy so rate limits are per client IP (before deployment)

## Evaluation (`evaluation/`)
- [ ] EV-01 Dataset preparation scripts
- [ ] EV-02 MLflow experiment tracking
- [ ] EV-03 Optional NLI fine-tuning experiment
