# VerifAI: Project Blueprint (Single Source of Truth)

> **For Copilot and any AI assistant working in this repository:**
> Read this file before generating or changing code. It describes what the system is, what is already built, what is planned, and the rules to follow. Do not remove planned features, rename planned modules, or change the architecture without being told to. If a request conflicts with this document, point out the conflict first.
> Mark items as done in Section 17 when they are completed.

---

## 1. Project summary

**Title:** Design and Development of an AI-Powered System for Verifying AI-Generated Academic Information among University Students

**Classification:** Artificial Intelligence, Machine Learning, Natural Language Processing, Information Retrieval, Software Engineering, with a Cybersecurity and Data Protection layer.

**What it is:** A web application where a university student pastes (later also uploads) text produced by a generative AI tool such as ChatGPT, Gemini or Claude. The system:

1. Extracts individual factual claims from the text.
2. Retrieves evidence for each claim from academic sources.
3. Compares each claim to the evidence using Natural Language Inference.
4. Validates any academic references (author, title, year, DOI).
5. Presents a transparent, evidence-backed report.

**Context:** Higher education, with relevance to Nigerian universities.

**Core principle:** The system is an *evidence-based verification assistant*, not a "truth detector". It must say when it does not have enough evidence.

**Three questions it answers:**
1. Is the information factually supported?
2. Can it be traced to credible sources?
3. Are the academic references authentic and correctly represented?

**Project title is fixed.** Cybersecurity is a dedicated component of design, implementation and testing, but it is not in the title.

---

## 2. Current status (update as work proceeds)

| Area | Status |
| --- | --- |
| Backend foundation (auth, sessions, security basics) | Done; startup requires the Alembic head, and backend tests migrate an isolated temporary database and verify schema parity and revision gating. |
| Frontend (Next.js) | Phase 2, P3-09, P4-14/P4-15/P4-25, and P6-09 complete: independent default-off evidence-search and reference-check opt-ins; matching privacy disclosures; claim-owned evidence, results filters and pagination, real progress/loading states, and claim-citation-aware reference empty state; field-by-field reference cards and safe links; history and profile flows. The 133-test Vitest suite, strict TypeScript check, and lint pass. |
| Database | SQLite is the final database; Alembic baseline and startup revision gate are implemented (SEC-03). Existing databases must be upgraded or backed up and stamped only after schema confirmation. Embeddings remain in memory. |
| Claim extraction | P3-01 to P3-11 backend done: spaCy, claim model/schema, background processing, startup recovery, claims endpoint, extraction/results UI, tests, in-text citation markers, and bounded standalone title/heading handling; Phase 8 quality assessment remains |
| Evidence retrieval | Retrieval v1 frozen. P4-01 to P4-15, P4-18 and P4-25 are implemented, including a three-second Semantic Scholar per-claim cap, shared request throttling, nonblocking abandoned-work handling, and claim-owned results cards. Semantic Scholar snippets are disabled by default and live response-shape validation is parked; CORE within P4-19 and P4-16, P4-17, P4-20, P4-21, P4-22, P4-23 and P4-24 remain deferred. Rank fusion stays OFF, DRAFT, not validated. Manual and passage-labelled probes are tuning observations only; formal Precision@5 evaluation remains in Phase 8 |
| NLI, reference checking, reports | P5-01 NLI wrapper and offline model-evaluation harness implemented; D-16 is proposed only. P6-01 to P6-09 are implemented, including the reference endpoint, separate opt-in, independent result polling, and field-by-field reference cards. DRAFT comparison thresholds and the constructed probe are not accuracy results; P5 verification and reports remain pending. |
| Document upload and malware scanning | Deferred until text pipeline works |
| Evaluation and security testing | Not started |

Development environment: Windows, VS Code, Python 3.13 (3.11 or 3.12 are also fine), Node 20 or newer. SEC-03 Alembic migrations are implemented; an existing development database must be safely upgraded or stamped as documented before use.

**Phase 4 known limitations (retrieval v1):** ranking is topic-overlap based; abstracts rarely hold exact dates, names or numbers; keyword and semantic search miss differently worded papers (including the 2023 DOI example); live results vary between runs; Semantic Scholar snippets and CORE are not equivalently tested or built; probe and hand-labelled observations are tuning observations only.

---

## 3. Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js (App Router), React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Database | SQLite (final); access through SQLAlchemy and `DATABASE_URL` |
| Auth | JWT bearer tokens, Argon2 password hashing |
| Rate limiting | slowapi |
| NLP | spaCy (`en_core_web_sm`), Hugging Face Transformers |
| Embeddings | Sentence Transformers (`all-MiniLM-L6-v2` first) |
| NLI | Pretrained `facebook/bart-large-mnli` or a DeBERTa-MNLI model |
| Evidence sources | Crossref, OpenAlex, Semantic Scholar, Europe PMC (where relevant) |
| ML evaluation | scikit-learn, pandas, NumPy, Matplotlib, Seaborn, Hugging Face Evaluate, PyTorch, MLflow |
| Testing | pytest, httpx TestClient (backend); Vitest (frontend) |

---

## 4. Repository structure

Target structure. `(done)` means it exists now.

```
verifai/
├── PROJECT_BLUEPRINT.md            this file
├── README.md                       (done)
├── docker-compose.yml              (legacy optional PostgreSQL setup; SQLite is final)
├── .gitignore                      (done)
├── backend/
│   ├── requirements.txt            (done)
│   ├── .env                        local only, never committed
│   ├── .env.example                (done)
│   ├── app/
│   │   ├── __init__.py             (done)
│   │   ├── main.py                 (done) app, lifespan, CORS, rate limiter, security headers, routers
│   │   ├── config.py               (done) settings from environment
│   │   ├── db.py                   (done) engine, SessionLocal, Base, get_db
│   │   ├── models.py               (done: User, VerificationSession, Claim, EvidenceSource) SQLAlchemy models
│   │   ├── schemas.py              (done) Pydantic request/response models
│   │   ├── security.py             (done) hashing, JWT, input sanitising
│   │   ├── deps.py                 (done) current_user, require_role
│   │   ├── limiter.py              (done) slowapi limiter
│   │   ├── routers/
│   │   │   ├── auth.py             (done)
│   │   │   ├── verification.py     (done: opt-in submit, extraction/retrieval, history, claims/evidence, get, delete)
│   │   │   ├── references.py       Phase 6
│   │   │   └── reports.py          Phase 7
│   │   ├── services/
│   │   │   ├── claim_extraction.py     Phase 3
│   │   │   ├── query_builder.py        P4-06
│   │   │   ├── passages.py             P4-07
│   │   │   ├── pipeline.py             Phase 3 background processing
│   │   │   ├── evidence_retrieval.py   Phase 4
│   │   │   ├── retrieval_limits.py     process-wide request limit, per-user quota, session semaphore
│   │   │   ├── evidence_dedupe.py      cross-source duplicate merging
│   │   │   ├── ranking.py             P4-10
│   │   │   ├── sources/
│   │   │   │   ├── base.py             shared source types and HTTP helper
│   │   │   │   ├── crossref.py         P4-02
│   │   │   │   ├── openalex.py         P4-03
│   │   │   │   ├── semantic_scholar.py P4-04
│   │   │   │   ├── europe_pmc.py       P4-05
│   │   │   │   ├── routing.py          P4-05
│   │   │   │   └── cache.py            P4-12
│   │   │   ├── claim_verification.py   Phase 5
│   │   │   ├── reference_checker.py    Phase 6
│   │   │   ├── report_generator.py     Phase 7
│   │   │   ├── source_scoring.py       Phase 4-5
│   │   │   └── file_security.py        upload validation and malware scan (deferred)
│   │   └── ml/
│   │       ├── __init__.py
│   │       ├── embedding_model.py      P4-08 / P4-09
│   │       └── nli_model.py            Phase 5
│   ├── evaluation/                 Phase 3/4 informal notes and manual probe inputs/outputs; Phase 8 datasets and metrics
│   │   ├── phase3-extraction-notes.md
│   │   ├── phase4-retrieval-notes.md
│   │   └── retrieval_gold.json
│   ├── alembic.ini                 (done; URL loaded from app.config settings)
│   ├── migrations/                 (done; explicit 0001_baseline)
│   ├── scripts/
│   │   ├── extract_preview.py      local extraction preview
│   │   ├── source_smoke_test.py    manual academic API connectivity check
│   │   ├── retrieval_probe.py      manual network diagnostic; never run by pytest
│   │   └── reset_evidence_table.py deprecated dev-only empty-table stopgap
│   └── tests/
│       ├── conftest.py             isolated temporary SQLite database and test fixtures
│       ├── test_api.py             (foundation API tests)
│       ├── test_claim_extraction.py Phase 3 extraction unit tests
│       └── test_pipeline_api.py    Phase 3 pipeline/API tests
└── frontend/                       Next.js app (Phase 2-4 user flows implemented)
    ├── app/
    │   ├── page.tsx                landing
    │   ├── login/
    │   ├── register/
    │   ├── dashboard/
    │   ├── verify/                 submission and processing
    │   ├── results/[id]/           claim results, evidence, references, report
    │   ├── history/
    │   └── profile/
    ├── components/
    │   ├── Navbar.tsx
    │   ├── Sidebar.tsx
    │   ├── TextInput.tsx
    │   ├── ClaimCard.tsx
    │   ├── ProcessingSteps.tsx
    │   ├── EvidenceCard.tsx
    │   ├── ReferenceCard.tsx
    │   ├── StatusBadge.tsx
    │   └── VerificationReport.tsx
    ├── services/
    │   └── api.ts                  all backend calls go through here
    └── types/
        └── verification.ts         shared TypeScript types matching backend schemas
```

---

## 5. Product requirements: the 11 screens

1. **Landing page.** Name and logo, short description, how verification works, sign-up and login, a prominent "start verifying" button, feature highlights. Tagline: *Verify before you rely. Check the accuracy of AI-generated academic information using evidence from credible sources.*
2. **Dashboard.** New verification, total verifications, supported / contradicted / unverified claim counts, recent activity, link to history, profile, and a short "how it works" explainer.
3. **Submission.** Large text area, optional title, academic subject selection, paste and clear controls, Verify button. Text only at first. No connection to ChatGPT or Gemini accounts is needed.
4. **Claim extraction and processing.** Shows each extracted claim and its processing status. Each claim is processed independently so problems can be located precisely.
5. **Evidence retrieval.** Shows retrieval progress. Keyword plus semantic search. Finding similar words is not enough; relevant passages must be identified.
6. **Claim verification results (central screen).** Per claim: the claim, status, explanation, supporting or contradicting evidence, source title, author or institution, publication date, link, and confidence only if calibrated.
7. **Reference verification.** Per reference: Matched, Partially matched, or Not located, with explanation.
8. **Evidence examination.** Opening a claim shows source documents, relevant passages, metadata, the relationship between evidence and claim, and links.
9. **Final report.** Session details, original text, number of claims, per-claim results and evidence, reference results, sources, claims needing further investigation. Downloadable or printable.
10. **Verification history.** Revisit and compare sessions, download previous reports, search and filter by date or subject.
11. **Profile and settings.** Name, email, password change, notification preferences, privacy and data management, account deletion.

### Verification outcomes (exactly three)

| Outcome | Meaning |
| --- | --- |
| Supported by evidence | Retrieved evidence reasonably supports the claim |
| Contradicted by evidence | Retrieved evidence conflicts with the claim |
| Insufficient evidence | Not enough evidence to decide |

### Reference outcomes (exactly three)

| Outcome | Meaning |
| --- | --- |
| Matched | Bibliographic details match a retrieved record |
| Partially matched | A similar publication exists but author, year or other details differ |
| Not located | No match found in searched databases. This does **not** prove the reference is fabricated; the UI wording must say so |

Reference checks compare: author, title, journal or publisher, year, DOI (exists and resolves to the right work), and overall citation consistency.

---

## 6. Distinguishing features (must be preserved)

1. Individual claim extraction
2. Evidence-based verification (no verdict without evidence)
3. Academic reference validation
4. Transparent verification (the student sees why)
5. Source credibility assessment
6. Multiple outcomes (supported, contradicted, insufficient)
7. Evidence traceability (links to the original material)
8. Verification history
9. Calibrated confidence, never unsupported accuracy percentages
10. Academic learning support (helping students build verification habits)

The central contribution is **evidence-backed, claim-level verification**. Never reduce output to a single "your answer is X% correct" score.

---

## 7. Backend: what exists now

### Configuration (`app/config.py`)
Environment-driven settings: `database_url` (default `sqlite:///./dev.db`), `jwt_secret`, `jwt_algorithm` (HS256), `jwt_expire_minutes` (60), `cors_origins` (default `http://localhost:3000`), `max_submission_chars` (20000), optional `contact_email` (blank by default; keep any real value only in the private `.env`), `source_cache_enabled` (default `true`), private `openalex_api_key`, `openalex_semantic_enabled` (default `true`), private `semantic_scholar_api_key`, `semantic_scholar_snippets_enabled` (default `false`), `retrieval_max_passages_to_embed` (40), `embedding_warmup_on_startup` (true), `max_claims_retrieval` (10), and `retrieval_session_budget_seconds` (120).

### Models (`app/models.py`)
- **User:** `id` (UUID string), `email` (unique, indexed, stored lowercase), `full_name`, `password_hash` (Argon2), `role` (default `student`), `created_at`.
- **VerificationSession:** `id` (UUID string), `user_id` (FK to users, cascade delete), `title`, `subject`, `original_text`, `status` (`pending` | `processing` | `completed` | `failed`), `created_at`.
- **Claim:** `id` (UUID string), indexed cascading `session_id`, `claim_text`, `source_sentence`, nullable `context_sentence`, `position`, `is_checkworthy`, nullable `skip_reason`, `status` (plain string: `extracted`, `retrieving`, `retrieved`, `no_evidence`, or `failed`; default `extracted`), `created_at`.
- **EvidenceSource:** `id` (UUID string), indexed cascading `claim_id`, source metadata and passage, combined `relevance_score`, `embedding_score`, `lexical_score`, credibility score/reason, work type, citation count, retraction flag, duplicate sources, flags, title-only and citation-hint flags, rank, `retrieved_at`. There is no embedding column.

### API endpoints (all under `/api`)

| Method | Path | Auth | Purpose | Rate limit |
| --- | --- | --- | --- | --- |
| POST | `/auth/register` | No | Create account (password 10 to 128 chars) | 5/min |
| POST | `/auth/login` | No | Returns JWT access token | 10/min |
| GET | `/auth/me` | Yes | Current user | default |
| DELETE | `/auth/me` | Yes | Delete account and all their sessions | default |
| POST | `/verification/submit` | Yes | Create a session; `search_external_sources` defaults false | 20/hour; opted-in quota 10/user/24h |
| GET | `/verification/history` | Yes | List the user's sessions, newest first | default |
| GET | `/verification/{id}/claims` | Yes | Ordered claims, including non-checkworthy claims | default |
| GET | `/verification/{id}/evidence` | Yes | Claim statuses and rank-ordered evidence | default |
| GET | `/verification/{id}` | Yes | One session including original text | default |
| DELETE | `/verification/{id}` | Yes | Delete one session | default |
| GET | `/health` | No | Health check | default |

Default limit is 120/minute per IP.

### Security already implemented
- Argon2 password hashing; no plaintext passwords.
- JWT bearer authentication via `deps.current_user`; `require_role` ready for RBAC.
- Ownership enforcement: another student's session returns **404**, not 403, to prevent ID probing.
- Login returns the same error for wrong password and unknown email, and verifies against a dummy hash so timing does not reveal whether an email exists.
- Registration conflict message is generic.
- Submission validation: minimum 20 and maximum 20000 characters; control characters stripped (`security.sanitise_submission`).
- External search occurs only when `search_external_sources=true`; the default path makes no source or embedding calls. The frontend opt-in includes the third-party notice, and the profile describes source logging and deletion limitations.
- Retrieval limits are 60 source requests/minute process-wide (waits, including retries), two concurrent retrieval sessions, and 10 opted-in submissions per user per 24 hours (in-memory prototype quota).
- CORS restricted to configured origins and to GET, POST, DELETE.
- Security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- Account deletion cascades to all of that user's data.

### Tests (`tests/`)
The backend tests isolate SQLite in a temporary file, upgrade it to Alembic head, and block non-loopback socket connections unless explicitly marked `network`. They cover migration/schema parity, source clients, fake-source orchestration, opt-in processing, quotas, ownership, cascades and safe failures. Run with `.venv\Scripts\python.exe -m pytest` from `backend/`; no live API or model is used in the ordinary suite. **Every new feature needs tests; existing tests must keep passing.**

---

## 8. Database design

### Choice
SQLite is the final database. All access goes through SQLAlchemy and `DATABASE_URL` (D-07); do not write database-specific SQL. Alembic migrations are the schema source of truth; startup requires the recorded revision to equal the migration head.

Compute embeddings per request and compare them in memory. Do not use a separate persistent vector database unless Phase 8 evaluation shows a need (D-11).

The explicit `0001_baseline` revision creates the complete current model schema, including the evidence passage-origin and section columns, constraints and indexes. Startup never calls `create_all` and never migrates automatically. New databases use `alembic upgrade head`; existing current schemas require a backup and `alembic stamp head`, which records a revision but does not validate or alter tables. See `docs/workflow/git-and-environment.md` for exact PowerShell commands. The old `add_missing_columns.py` and `reset_evidence_table.py` scripts are deprecated stopgaps.

### Tables

| Table | Status | Key columns |
| --- | --- | --- |
| `users` | Done | id, email, full_name, password_hash, role, created_at |
| `verification_sessions` | Done | id, user_id, title, subject, original_text, status, created_at |
| `claims` | Done (Phase 3-4) | id (UUID string), session_id (non-null indexed FK to verification_sessions, ON DELETE CASCADE), claim_text (text), source_sentence (text), context_sentence (nullable text), position (integer), is_checkworthy (boolean), skip_reason (nullable string: question / instruction / opinion / first_person / meta / too_short / no_verb / other / title or heading), status (plain string; default `extracted`; `extracted` / `retrieving` / `retrieved` / `no_evidence` / `failed`), created_at (timezone-aware UTC) |
| `claim_citations` | P3-10 backend done | id, claim_id (FK to claims, ON DELETE CASCADE), raw_marker, authors, year |
| `evidence_sources` | Done (P4-01/13) | id (UUID string), claim_id (non-null indexed FK to claims, ON DELETE CASCADE), source_api (crossref / openalex / semantic_scholar / europe_pmc), external_id, title, authors (JSON list), institution, venue, year, doi, url, passage_text, passage_origin, passage_section_name, combined relevance_score, embedding_score, lexical_score, credibility score/reason, work_type, cited_by_count, is_retracted, also_found_in (JSON list), flags (JSON list), title_only, matches_cited_hint, rank, retrieved_at |
| `verification_results` | Phase 5 | id, claim_id, label (supported / contradicted / insufficient), nli_scores, explanation, calibrated_confidence, model_name, model_version, created_at |
| `academic_references` | Phase 6 | id, session_id, raw_text, parsed_author, parsed_title, parsed_year, parsed_doi, match_status (matched / partial / not_located), matched_record (JSON), notes |
| `reports` | Phase 7 | id, session_id, generated_at, file_path or content, format |
| `model_evaluations` | Phase 8 | id, model_name, dataset, metrics (JSON), created_at |
| `audit_logs` | Security | id, user_id, action, ip, created_at |

**Relationships:** a user has many sessions; a session has many claims and many references; a claim has many evidence sources, in-text `ClaimCitation` markers, and one result. Store model identifiers, versions and timestamps so every result is traceable and reproducible.

---

## 9. Verification pipeline (target flow)

1. Student submits text (`POST /verification/submit`). Session saved with status `pending`; `search_external_sources` defaults to `false`.
2. A background task atomically claims it with `UPDATE ... WHERE status = 'pending'`, using its own database session, and marks it `processing`.
3. **Claim extraction:** spaCy sentence segmentation, NER and dependency parsing; save all sentences including non-checkworthy ones in source order. Zero claims are valid.
4. If external search is false, make no source or embedding calls, leave claims `extracted`, and complete the session. If explicitly true, warm the embedding model once, then process checkworthy claims in order, up to 10 per session by default and within a 120-second session budget; at most three claims run concurrently and later claims remain `extracted`.
5. Transition each opted-in claim through `retrieving` and then `retrieved`, `no_evidence`, or `failed`. Query Crossref/OpenAlex with core-keyword, generic-noun and natural variants; query Semantic Scholar only with its private API key configured and Europe PMC only when biomedical routing matches, using the core keyword query for both. Use claim-only queries and retrieve/rank **passages**, not just documents.
6. Merge cross-source duplicates, group passages by work identity, keep the best passage per work (optionally one qualifying second passage), and return at most five distinct works. Score credibility, persist evidence in claim order and continue after claim-level errors. Cap source API traffic at 60 requests/minute (including retries), retrieval concurrency at two sessions, and external-search submissions at 10/user/24h in process memory.
7. Later phases add:
   - **NLI:** premise = evidence passage, hypothesis = claim. Entailment maps to Supported, contradiction to Contradicted, neutral to Insufficient.
   - **Aggregation:** combine NLI output, retrieval quality and source credibility. Handle conflicting sources. **Abstain (Insufficient) when evidence is weak.**
   - **Reference checking** in parallel with claim verification.
8. Extraction failure marks the session `failed`; source/model errors mark only the affected claim `failed`, while the session completes. On startup, mark leftover `processing` sessions as `failed`.
9. The frontend polls session status and claim retrieval statuses, then displays extraction progress and ranked evidence cards. Search is opt-in, its privacy disclosure appears on `/verify` and `/profile`, and steps 3 and 4 remain future-phase work.

### Important technical rules
- Semantic similarity finds relevant material; it does not establish truth.
- NLI classifies the relation between two texts; it does not prove the source is trustworthy. Source selection and credibility scoring are required.
- Some APIs give only metadata and abstracts. Make strong judgements only when accessible text actually addresses the claim.
- Confidence shown to users must be **calibrated and evaluated** first. If it is not, do not display a numeric confidence.
- Never claim to be an absolute truth detector in UI copy.

---

## 10. Machine learning plan

| ML use | Model or tool |
| --- | --- |
| Claim extraction | spaCy, plus a pretrained transformer for harder cases |
| Semantic embeddings | `sentence-transformers/all-MiniLM-L6-v2`, fixed revision in `docs/architecture/ml-models.md`; compare alternatives later |
| NLI | `facebook/bart-large-mnli` or DeBERTa-MNLI (smaller fallback if hardware is slow) |
| Source relevance ranking | Embedding similarity, optionally a cross-encoder re-ranker |

**Training approach:** pretrained models first. Fine-tune an NLI model (for example on SciFact-style data) only if evaluation shows pretrained models are insufficient. Do not train from scratch.

---

## 11. Datasets and evaluation

**Datasets:** SciFact (most relevant), FEVER, VitaminC, MNLI, public publications for retrieval and reference tests, and a small custom labelled dataset of claims relevant to Nigerian university students.

**Data splits:** separate train, validation and test sets. Split by **source document**, not randomly by claim, to prevent leakage.

**Metrics:**

| Area | Metrics |
| --- | --- |
| Claim verification | Accuracy, precision, recall, F1 (per class and macro), confusion matrix |
| Retrieval | Precision@K, Recall@K, MRR, NDCG |
| Calibration | Calibration curves or expected calibration error before showing confidence |
| Usability | System Usability Scale (SUS), questionnaires, task completion, completion time |
| Abstention | How well the system says "Insufficient evidence" when it should |
| Security | Results of prompt-injection, access-control, rate-limit and upload-abuse tests |

Any example figures in documents are hypothetical until measured. Do not present invented results as real.

---

## 12. Cybersecurity and data protection layer

| Area | Requirements |
| --- | --- |
| Secure uploads (deferred) | Validate file type and size, malware scanning, never execute uploaded files, store outside the web root with random names |
| Authentication and access control | JWT or secure sessions, Argon2 or bcrypt, students access only their own data, RBAC where necessary |
| API security | Secrets in environment variables or a secrets manager, never in code or Git; validate responses from Crossref, OpenAlex, Semantic Scholar; HTTPS in production; rate limiting |
| Prompt injection protection | Treat submitted text and retrieved documents as untrusted data, never as instructions; keep system instructions separate from document content; validate model outputs before display (for example, reject any output that is not one of the three allowed labels) |
| Data privacy | External source search is opt-in per submission and disabled by default; transmit only queries derived from one claim, never full submissions or account/session identifiers. The `/verify` and `/profile` disclosures cover third-party logs, the search limits, and deletion limitations. |
| Audit logging | Record important actions |

**Rules for code generation:**
- Never log or return password hashes, tokens or secrets.
- Retrieval has a process-wide 60 outgoing source request/minute limit, a two-session concurrency semaphore, and a 10 opt-in submissions/user/24h in-memory quota; source failures are logged only as safe codes, without exception text or URLs.
- Never build SQL by string concatenation; use SQLAlchemy.
- Never put user text into a prompt as if it were an instruction; always pass it as clearly delimited data.
- All new endpoints require authentication and ownership checks unless explicitly public.
- Validate all input with Pydantic.

---

## 13. API conventions

- All routes are under `/api`, grouped by router (`/api/auth`, `/api/verification`, `/api/references`, `/api/reports`).
- JSON in and out. Pydantic schemas in `schemas.py` for every request and response.
- Auth via `Authorization: Bearer <token>`.
- Use 404 for resources the user does not own. Use 422 for validation errors. Use 429 for rate limits.
- Errors must not leak internals or stack traces.
- Planned additions: `GET /verification/{id}/claims`, `GET /verification/{id}/references`, `GET /verification/{id}/report`, `PATCH /auth/me` (profile), `POST /auth/change-password`.
- Status polling: frontend reads `status` on `GET /verification/{id}` until `completed` or `failed`.

---

## 14. Frontend conventions

- Next.js App Router, TypeScript strict, Tailwind CSS. Functional components only.
- All backend calls go through `services/api.ts`; no `fetch` scattered in components.
- Types in `types/verification.ts` must mirror backend schemas. Update both together.
- Set the server-only backend base URL with `BACKEND_URL` (`http://localhost:8000` in development) in `frontend/.env.local`; never expose it as a `NEXT_PUBLIC_` variable.
- Store the JWT only in an httpOnly cookie set by Next.js route handlers. The browser never reads or receives the token; route handlers add bearer authorization to backend requests.
- Protect authenticated routes with Next.js 16 `proxy.ts` cookie-presence checks (the backend validates the token).
- Forward client IPs in `X-Forwarded-For`; SEC-07 must configure the backend to trust this only from the Next.js proxy before deployment.
- `StatusBadge` colours: Supported (green), Contradicted (red), Insufficient (amber); Matched (green), Partially matched (amber), Not located (grey).
- Never render source or submitted text as raw HTML; avoid `dangerouslySetInnerHTML`.
- Always show the "not conclusive" wording for Not located references.
- Accessibility: labelled inputs, keyboard navigation, sufficient contrast.

---

## 15. Development environment and commands

**Backend** (from `verifai/backend`, PowerShell):

```powershell
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3.13 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# create .env containing: JWT_SECRET=<long random string>
& .\.venv\Scripts\python.exe -m alembic -c .\alembic.ini upgrade head
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

For existing current databases, backup before stamping; use the full migration
and downgrade procedures in `docs/workflow/git-and-environment.md`.

**Frontend** (from `verifai/frontend`):

```powershell
# .env.local: BACKEND_URL=http://localhost:8000 (server-only)
npm install
npm run dev                          # http://localhost:3000
```

**Later phases:**

```powershell
pip install -r backend/requirements.txt     # includes pinned CPU PyTorch and sentence-transformers
python -m spacy download en_core_web_sm        # Phase 3
pip install scikit-learn pandas matplotlib seaborn datasets evaluate mlflow   # Phase 8
```

Add each new dependency to `requirements.txt` with a pinned version.

---

## 16. Development phases

| Phase | Scope |
| --- | --- |
| 1 | Backend foundation: auth, sessions, security basics (done) |
| 2 | Frontend foundation: landing, register, login, dashboard, submission, history, profile, connected to the API |
| 3 | NLP claim extraction and results screen: spaCy, `claims` table, background processing, prompt-injection-safe handling, and neutral extracted/not-checked presentation |
| 4 | Evidence retrieval: source clients, claim-derived keyword/semantic queries, passage extraction/ranking, credibility, opt-in UI and live per-claim evidence; P4-19/P4-20 and known-claim Precision@5 evaluation remain. Semantic Scholar snippets are disabled by default pending live-shape validation. |
| 5 | NLI verification: pretrained NLI model, three labels, aggregation, abstention, explanations, `verification_results` table |
| 6 | Reference verification: citation extraction, database lookups, DOI check, three match outcomes |
| 7 | Reports and history: results and evidence screens, downloadable or printable report |
| 8 | Evaluation and security testing: datasets, metrics, retrieval metrics, calibration, SUS usability study, prompt-injection, access-control, rate-limit and upload-abuse tests |
| Deferred | Document upload with malware scanning; audit logging; HTTPS and production configuration |

---

## 17. Implementation checklist

Tick items as they are completed.

**Backend**
- [x] FastAPI app, config, database layer
- [x] User model, Argon2 hashing, JWT auth
- [x] Verification session model and endpoints
- [x] Ownership checks, rate limiting, security headers, input sanitising
- [x] Account deletion cascade
- [x] Backend test suite (foundation, Phase 3, source clients, and Phase 4 service units)
- [x] `claims` table, schemas, and rule-based claim extraction service
- [x] Background processing after submit
- [x] Session status transitions, failure handling, and startup recovery
- [x] Ordered, ownership-checked claims endpoint
- [x] Phase 3 tests; quality assessment follows in Phase 8
- [x] Frontend claim extraction progress and results screen (P3-09)
- [x] Capture in-text citation markers per claim (P3-10 backend)
- [x] P3-11 detect and drop a pasted title line before sentence splitting
- [x] `EvidenceSource` model/schema and Crossref/OpenAlex clients (P4-01 to P4-03)
- [x] Evidence metadata columns, empty-table dev reset utility, and claim retrieval statuses (P4-13 backend)
- [x] Claim query builder (P4-06)
- [x] Passage extraction with weak title-only fallback (P4-07)
- [x] Rule-based source credibility heuristic (P4-11; tune in Phase 8)
- [x] Process-local source search cache (P4-12)
- [x] Third-party query privacy notice and opt-in on `/verify`, with privacy/deletion details on `/profile` (P4-15)
- [x] Semantic Scholar/Europe PMC clients and biomedical routing (P4-04/P4-05)
- [x] Lazy fixed-revision embedding wrapper and in-memory similarity ranking (P4-08/P4-09; no persistent vector store)
- [x] Draft passage ranking and duplicate merging (P4-10; evaluate weights in Phase 8)
- [x] Opt-in retrieval orchestration, persistence, safe per-claim failures, resource limits and evidence endpoint (P4-13 backend; mocked tests)
- [x] Retrieval progress UI, evidence cards and student privacy notice (P4-14/P4-15)
- [x] Claim-owned evidence, results summary filters, pagination, and honest loading states (P4-25)
- [x] Retrieval probe baseline and after-tuning output saved; formal known-claim Precision@5 evaluation remains in Phase 8
- [x] OpenAlex/Crossref work-type normalization, keyword-plus-natural OpenAlex search, and bounded DOI abstract enrichment (mocked transport tests)
- [x] OpenAlex semantic query, private API-key handling, cost reporting and graceful budget exhaustion (P4 semantic follow-up)
- [x] Prioritize enrichment by title relevance; preserve relevant title-only records using the raw score threshold and weak-evidence flag
- [x] Passage embedding prefilter, 128-token model cap, background warm-up, and per-stage timing/cost probe (P4-18)
- [ ] P4-23 rank-fusion or cross-encoder validation (deferred backlog)
- [ ] P4-16 neutral counter-evidence query (deferred)
- [ ] P4-24 student-selected claims to search (backend change)
- [ ] P4-17 optional cross-encoder re-ranker (deferred)
- [ ] P4-19 full-text sources: Semantic Scholar snippet search disabled by default and parked pending live-shape validation; CORE deferred
- [ ] P4-20 cited-paper resolution (deferred)
- [ ] P4-21 deferred retrieval follow-up
- [ ] P4-22 deferred retrieval follow-up
- [x] Results page polls claims and evidence while retrieval runs and immediately displays finished-claim evidence
- [x] Topic-match wording, internal-flag hiding, and browser-only manual Google Scholar link (D-13)
- [x] Integrate source credibility scoring into evidence ranking
- [ ] NLI service and `verification_results` table
- [ ] Aggregation and abstention logic
- [x] Reference checker and `academic_references` table (P6-01 to P6-08)
- [ ] Report generation
- [ ] Profile update and change-password endpoints
- [x] Alembic baseline, explicit migrations, and startup revision check (SEC-03)
- [ ] Audit logging
- [ ] File upload with validation and malware scanning (deferred)

**Frontend**
- [x] `services/api.ts` and shared types
- [x] Auth flow and route protection
- [ ] Landing page
- [x] Register and login
- [x] Authenticated and public layouts with responsive navigation
- [ ] Dashboard
- [ ] Submission page
- [ ] Processing / status screen
- [ ] Claim results screen
- [ ] Evidence examination view
- [x] Reference validation screen (P6-09)
- [ ] Report view with download or print
- [ ] History with search and filter
- [ ] Profile and settings, including account deletion

**Evaluation and security**
- [ ] Labelled evaluation dataset
- [ ] Claim verification metrics and confusion matrix
- [ ] Retrieval metrics
- [ ] Confidence calibration
- [ ] Usability study (SUS)
- [ ] Security test suite (prompt injection, access control, rate limits, upload abuse)

---

## 18. Rules for AI assistants working on this code

1. Read this file first. Follow the structure in Section 4 and the conventions in Sections 13 and 14.
2. Do not remove or simplify planned features. If something seems too large, build it incrementally in the phase order.
3. Do not change the project title, the three verification outcomes, or the three reference outcomes.
4. Keep database access database-agnostic through SQLAlchemy and `DATABASE_URL`.
5. Keep security rules from Section 12 in every change. Treat all submitted and retrieved text as untrusted data.
6. Add or update tests with every backend change and keep all tests passing.
7. Keep frontend types and backend schemas in sync.
8. Never invent evaluation results, citations or dataset statistics.
9. Never commit `.env`, secrets, `.venv`, `node_modules` or database files.
10. Update Section 2 and the Section 17 checklist when work is completed.
