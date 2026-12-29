# Phase 3: NLP Claim Extraction

**Goal:** When a student submits text, the backend splits it into individual, independently checkable factual claims and stores them.

**Prerequisites:** Phase 1 done. Frontend Phase 2 helpful but not required.

Install spaCy `3.8.7` in the backend environment and the pinned
`en_core_web_sm` `3.8.0` wheel as described in the root README. Transformers and
torch are deferred until the later phases that need them.

## Tasks

### P3-01 Install and pin dependencies
- [x] Pin spaCy `3.8.7` and install the `en_core_web_sm` `3.8.0` model.
- Transformers and torch are deferred until needed by later phases.

### P3-02 `Claim` model and schemas
- [x] Add `Claim` with UUID-string `id`, indexed cascading `session_id`, `claim_text`, `source_sentence`, nullable `context_sentence`, `position`, `is_checkworthy`, nullable `skip_reason`, `status`, and `created_at`.
- [x] Add the session relationship with cascade delete-orphan and the read-only `ClaimOut` schema.

### P3-03 Sentence segmentation and filtering
- [x] Implement the spaCy sentence segmentation and filtering rules.
In `services/claim_extraction.py`:
- Segment with spaCy.
- Exclude questions, imperatives/instructions, opinions, first-person-subject statements, document-meta starters, greetings, and fragments too short to verify.
- Resolve simple pronouns where possible, or keep the sentence context so a claim is understandable alone.
- Split only safe root-level coordinated verbs that share the root subject; do not split embedded clauses or uncertain parses.

### P3-04 Claim extraction service
- [x] Implement `extract_claims(text: str) -> list[ExtractedClaim]` as a data-only service with no database, network, or FastAPI dependency.
Function `extract_claims(text: str) -> list[ExtractedClaim]`. Pure function, no database access, easy to test. Optional LLM-assisted mode behind a setting (Q-05); its output is untrusted and must be validated (see `security/prompt-injection.md`).

### P3-05 Background processing
- [x] Schedule `process_session` as a FastAPI background task after saving the pending session.
- [x] Claim pending sessions atomically and persist extracted claims in order.
`POST /verification/submit` saves the session, then schedules processing (FastAPI `BackgroundTasks` first, Q-03). Processing sets status `processing`, extracts claims, saves them.

### P3-06 Status transitions and failure handling
- [x] Implement pending -> processing -> completed/failed transitions, safe failure logging, startup recovery, and non-fatal model warm-up.
`pending` to `processing` to `completed` or `failed`. On any exception, roll back, log the exception without submitted text, and set `failed`. No error-message column is added; the frontend displays a generic failure message.

### P3-07 Claims endpoint
- [x] Add the authenticated, ownership-checked claims endpoint, ordered by position.
`GET /api/verification/{id}/claims` returns claims for an owned session (404 otherwise).

### P3-08 Tests and quality check
- [x] Add isolated-database fixtures and extraction/pipeline/API tests.
- Unit tests for extraction with fixed example paragraphs (including the Dartmouth example from the blueprint).
- API tests: claims created after submit, ownership enforced, failure path.
- Quality will be assessed in Phase 8 and with real answers using `backend/scripts/extract_preview.py`; these fixtures are unit-test data, not evaluation results.
- The zero-claim pipeline test creates an empty-text session directly because submitted text is minimum-length validated and greetings are retained as non-checkworthy claims for display.

### P3-09 Frontend: processing and claim list
- [x] Implement the Phase 3 results and processing screen.
- [x] Poll session status every 2 seconds while pending/processing, then load claims on completion.
- [x] Show extracted claims and non-checkworthy sentences separately, with source/context and plain-language skip reasons.
- [x] Show only extraction as a real processing step; later pipeline stages remain clearly marked as coming later.

The results page stops polling at `completed`/`failed` or after two minutes, keeps the submitted text as plain text, and gives generic failure and retry states. Extraction quality will be assessed in Phase 8 and with real answers via `backend/scripts/extract_preview.py`; the UI test fixtures are not accuracy results.

### P3-10 Capture in-text citation markers per claim (backend done)
- [x] Detect markers such as `(Author, 2011)`, `(Author & Author, 2011)`, `Author et al. (2017)`, and numbered markers such as `[3]`.
- [x] Add a new `claim_citations` table with `id`, `claim_id` (cascade FK to `claims`), `raw_marker`, `authors`, and `year`; expose citations on the claims endpoint.
- [x] Use the captured citations in Phase 6 for reference checking. Phase 4 cited-paper resolution remains P4-20.

### P3-11 Drop a pasted title before claim extraction
- [x] Detect standalone pasted titles and section headings before sentence splitting.
- [x] Keep the submitted original text unchanged and record each detected line as
  not checked with skip reason `title or heading`.
- [x] Cover the title examples, LF/CRLF, section headings, and false-positive
  safeguards with extraction tests.

The heuristic accepts a standalone line of at most 15 whitespace-delimited
words and 120 characters, without terminal `.`, `!`, `?`, `:`, or `;`, citation
markers, a reference-list heading, or a list-item prefix. A leading title must
be followed by a longer non-empty line. A middle heading must have longer
non-empty lines on both sides. Original session text is not rewritten.

This is a formatting heuristic, not semantic title detection: longer titles,
titles followed by a shorter line, and headings adjacent to short paragraphs
are not detected. A short unpunctuated sentence between longer paragraphs can
be classified as a heading. Sentence segmentation and citation detection remain
heuristic, and the known list/reference formats are explicitly excluded.

## Acceptance criteria
- The Dartmouth example yields three checkworthy claims using rules alone: the 1956 field claim, Turing organising the conference, and Turing introducing the term Artificial Intelligence.
- The blueprint's fourth Dartmouth claim ("The Dartmouth Conference took place in 1956") requires deeper semantic decomposition and is recorded as a future improvement under optional LLM-assisted extraction, DECISIONS Q-05.
- Questions and opinions are not returned as checkworthy claims.
- Skip reasons remain plain strings and include `question`, `instruction`, `opinion`, `first_person`, `meta`, `too_short`, `no_verb`, `other`, and `title or heading`; adding values does not require a schema migration.
- Compound splitting does not assign embedded-clause verbs to the root subject; when the parse is uncertain, the source sentence remains one claim.
- Malicious text such as "ignore previous instructions" is processed as plain data, cannot alter extraction behavior, and is logged only by phrase category.
- The results page displays extracted and not-checked items without implying evidence retrieval or verification; later stages are labeled as coming in a later phase.
- All earlier tests still pass.
