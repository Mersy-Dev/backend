# Database Architecture

## Engine choice (D-11; resolves Q-01)
SQLite is the final database. Use SQLAlchemy and `DATABASE_URL` for all database access (D-07); do not write raw database-specific SQL. IDs are UUID strings. Timestamps are timezone-aware UTC.

## Similarity ranking
Compute embeddings per request and compare them in memory; no persistent vector store is planned. Add one only if Phase 8 evaluation shows a need.

## Tables
| Table | Phase | Columns |
| --- | --- | --- |
| `users` | 1 (done) | id, email, full_name, password_hash, role, created_at |
| `verification_sessions` | 1 (done) | id, user_id, title, subject, original_text, status, created_at |
| `claims` | 3-4 | id (UUID string), session_id (non-null indexed FK to verification_sessions, ON DELETE CASCADE), claim_text (text), source_sentence (text), context_sentence (nullable text), position (integer), is_checkworthy (boolean), skip_reason (nullable string: question / instruction / opinion / first_person / meta / too_short / no_verb / other), status (plain string; default `extracted`; `extracted` / `retrieving` / `retrieved` / `no_evidence` / `failed`), created_at (timezone-aware UTC) |
| `claim_citations` | 3 (P3-10 backend done) | id, claim_id (FK to claims, ON DELETE CASCADE), raw_marker, authors, year |
| `evidence_sources` | 4 | id (UUID string), claim_id (non-null indexed FK to claims, ON DELETE CASCADE), source_api (crossref / openalex / semantic_scholar / europe_pmc), external_id, title (string, max 500), authors (JSON list of strings), institution (nullable string), venue (nullable string), year (nullable integer), doi (nullable string), url (nullable string), passage_text (nullable text), `relevance_score` (nullable float; combined relevance), `embedding_score` (nullable float), `lexical_score` (nullable float), `credibility_score` (nullable float), `credibility_reason` (nullable string), `work_type` (nullable string), `cited_by_count` (nullable integer), `is_retracted` (boolean, default false), `also_found_in` (JSON list, default empty), `flags` (JSON list, default empty), `title_only` (boolean, default false), `matches_cited_hint` (boolean, default false), `rank` (integer, default 0), `retrieved_at` (timezone-aware UTC) |
| `verification_results` | 5 | id, claim_id (unique), label, nli_scores, explanation, calibrated_confidence, model_name, model_version, created_at |
| `academic_references` | 6 (P6-01 backend done) | id, session_id, position, raw_text, parsed_authors, parsed_title, parsed_venue, parsed_year, parsed_doi, parse_quality, match_status, matched_record, field_checks, flags, in_text_markers, notes, created_at; unique session_id/position |
| `reports` | 7 | id, session_id, generated_at, format, content/file_path |
| `audit_logs` | SEC-02 | id, user_id, action, resource, ip, created_at |
| `model_evaluations` | 8 | id, model_name, dataset, metrics, created_at |

## Relationships
User 1..n VerificationSession; Session 1..n Claim; Session 1..n AcademicReference; Claim 1..n EvidenceSource; Claim 1..1 VerificationResult; Session 1..n Report. P3-10 plans Claim 1..n ClaimCitation. Deleting a user cascades through everything.

## Migrations
Alembic is implemented as SEC-03. The explicit `0001_baseline` revision
creates the complete current model schema, including `passage_origin`,
`passage_section_name`, foreign keys and indexes. Each later schema change
must be a reviewed migration; never edit an applied revision. Future Phase 5
tables must be introduced by a new revision rather than added to the baseline.
For example, adding `verification_results` will require migration `0002`
with a reviewed downgrade.

Startup compares the database's recorded revision with the Alembic head and
refuses to start if it is unversioned or out of date. It never calls
`create_all` or runs migrations automatically. New databases use
`alembic upgrade head`. An existing database may use `alembic stamp head` only
after a backup and confirmation that its schema exactly matches the current
baseline; stamping does not repair or validate tables.

Use the PowerShell procedures in `workflow/git-and-environment.md`. The
dev-only `scripts/add_missing_columns.py` and
`scripts/reset_evidence_table.py` are deprecated stopgaps, not migration
tools.
