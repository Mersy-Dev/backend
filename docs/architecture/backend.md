# Backend Architecture

## Layers
`routers/` (HTTP, validation, auth) call `services/` (business logic), which use `ml/` (models) and `models.py` (database). Routers never contain business logic; services never import FastAPI request objects.

## Module responsibilities
| Module | Responsibility |
| --- | --- |
| `main.py` | App creation, middleware, router registration, and startup Alembic-head check |
| `config.py` | Environment settings (single `settings` object) |
| `db.py` | Engine, `SessionLocal`, `Base`, `get_db` |
| `models.py` | SQLAlchemy tables |
| `schemas.py` | Pydantic request/response models |
| `security.py` | Hashing, JWT, sanitising |
| `deps.py` | `current_user`, `require_role` |
| `limiter.py` | Rate limiter |
| `routers/*.py` | Endpoint definitions |
| `services/claim_extraction.py` | Text to claims |
| `services/query_builder.py` | Claim-only search queries and citation hints |
| `services/passages.py` | Abstract windows and title-only fallback passages |
| `services/evidence_dedupe.py` | Merge matching work records across source APIs |
| `services/ranking.py` | In-memory embedding/lexical passage ranking and title-only penalty |
| `services/pipeline.py` | Atomically claim and process pending sessions; persist claims and statuses |
| `services/evidence_retrieval.py` | Claims to evidence passages |
| `services/sources/work_types.py` | Normalize OpenAlex and Crossref types to the scoring vocabulary |
| `services/retrieval_limits.py` | Shared source-request limiter, in-memory per-user submission quota, and retrieval-session semaphore |
| `services/sources/base.py` | `SourceRecord`, typed source errors, and bounded shared HTTP client |
| `services/sources/crossref.py` | Crossref works search and validated DOI lookup |
| `services/sources/openalex.py` | OpenAlex keyword and semantic works search, single/batched DOI lookup, and abstract reconstruction |
| `services/sources/semantic_scholar.py` | Semantic Scholar paper search; snippet and batch lookup are disabled unless explicitly enabled, with optional API key and minimum-interval throttle |
| `services/sources/europe_pmc.py` | Europe PMC search, safe abstract text extraction, and retraction metadata |
| `services/sources/routing.py` | Biomedical keyword/subject heuristic for Europe PMC routing |
| `services/sources/cache.py` | Process-local TTL/LRU caches for source searches and batched DOI lookups |
| `services/source_scoring.py` | Rule-based source credibility heuristic |
| `ml/embedding_model.py` | Lazy, thread-safe, fixed-revision Sentence Transformers wrapper; non-blocking startup warm-up, session fallback, and serialized encoding |
| `services/claim_verification.py` | NLI aggregation, abstention |
| `services/citation_extraction.py` | Local reference-list and in-text citation extraction and parsing |
| `services/reference_checker.py` | Opt-in Crossref/OpenAlex reference lookup and field comparison |
| `services/report_generator.py` | Report assembly |
| `services/file_security.py` | Upload validation (deferred) |
| `ml/embedding_model.py` | Sentence embeddings |
| `ml/nli_model.py` | NLI inference |

## Rules
- New config goes in `config.py` and `.env.example`.
- Heavy models load once, not per claim. When enabled, embedding warm-up runs in a non-blocking background thread at startup; opted-in sessions retain a warm-up fallback.
- Embeddings use the fixed `sentence-transformers/all-MiniLM-L6-v2` model and pinned revision; set `trust_remote_code=False`. `EMBEDDING_MODEL_PATH` may point to a local copy for offline use. The loader is lazy and thread-safe.
- Embeddings and similarity calculations stay in memory; do not add a vector database or embedding column (D-11). Concurrent encoding uses the shared model under a lock.
- The ranking weights measure topic overlap and the threshold is a draft heuristic for Phase 8 evaluation, not a verdict or validated setting.
- Pipeline work runs outside the request cycle (background task).
- Startup warms the spaCy model without blocking app startup on model-load errors, and marks sessions left `processing` as `failed`.
- A pipeline worker uses its own `SessionLocal` and an `UPDATE ... WHERE status = 'pending'` transition so a session is processed once.
- Backend tests set `DATABASE_URL` to a temporary SQLite file in `tests/conftest.py`, apply the Alembic head there, and isolate tests from `dev.db`; an autouse socket guard blocks non-loopback network connections unless a test is explicitly marked `network`.
- Startup compares the recorded database revision with the Alembic head and refuses unversioned or outdated databases. It never invokes `create_all` or upgrades automatically. SEC-03's explicit baseline and migration workflow are implemented; the deprecated SQLite scripts are not schema migration tools.
- An opted-in session processes at most three claims concurrently; the session worker persists results in claim order and isolates claim failures. The two-session semaphore, shared request limiter and session budget remain in force.
- External source clients use fixed HTTPS base URLs, pass queries as parameters, validate DOI path/filter values and cap responses at 2 MB. Crossref/OpenAlex/Europe PMC retain the shared bounded retries; Semantic Scholar uses at most two attempts for 429 and a single three-second per-claim budget across its paper, snippet and batch requests.
- Per-request source diagnostics record seconds, attempts, status codes and back-off seconds without response text. Semantic Scholar paper, snippet and batch requests share one 3-second per-claim elapsed-time cap, including request limiter/throttle waits, retry wait and request time; a final failed 429 retry trips the session circuit before another endpoint is attempted.
- Retrieval diagnostics distinguish an observed numeric OpenAlex cost from an unavailable cost; an absent or non-numeric `meta.cost_usd` is never reported as zero.
- OpenAlex 429 diagnostics retain only the whitelisted category `rate limit`, `budget`, or `unclassified`; response bodies are never logged or returned. The current retrieval path continues to block remaining OpenAlex calls for that claim after a 429.
- Set the Crossref/OpenAlex polite-pool `CONTACT_EMAIL` only through private environment configuration. Add the custom User-Agent and `mailto` parameter only when configured; never log submitted text, response bodies, or contact details.
- Keep `SEMANTIC_SCHOLAR_API_KEY` only in private environment configuration. Send it as an `x-api-key` header only when configured; never place it in a URL, log it, or include it in errors. Snippet search is additionally gated by `SEMANTIC_SCHOLAR_SNIPPETS_ENABLED` (default `false`) and remains parked pending live-shape validation. When enabled with a key, snippet/paper/batch requests use the shared limiter and 1.1-second throttle.
- When the optional OpenAlex key is configured, budget approximately USD 1/day (about 230 claims/day at current query usage), shared by all users. Exhaustion degrades gracefully: stop OpenAlex calls for the affected claim and continue with other sources.
- The Semantic Scholar paper search is available when its optional key is configured. Snippet search and its batched CorpusId metadata lookup require both the key and the explicit snippets-enabled setting. Unresolved snippet metadata remains unknown rather than receiving an invented credibility score.
- Keep source base URLs fixed in code and pass query text as parameters. Europe PMC routing is a documented heuristic and must be evaluated in Phase 8; do not query Europe PMC unless it returns true.
- Treat API titles and abstracts as untrusted data; sanitize and length-cap them before returning records.
- External search is opt-in per submission (`search_external_sources`, default `false`). Short search phrases derive from individual claims, never the full submission or account data. When enabled, OpenAlex semantic search additionally sends the claim sentence; `OPENALEX_SEMANTIC_ENABLED` can disable it. If a returned record lacks an abstract, up to 40 relevance-prioritized validated DOI identifiers may be sent in at most two OpenAlex batches. OpenAlex budget errors stop its remaining requests for the claim while other sources continue. The opt-in notice discloses these data flows.
- Crossref and OpenAlex use core-keyword, generic-noun and natural-language variants; OpenAlex may also receive one semantic query, while Semantic Scholar and Europe PMC use only the core keyword query. Generic nouns are not quoted or required. Each query requests up to 10 records; evidence is grouped by work identity before returning at most five distinct works.
- Normalize OpenAlex and Crossref publication types to the internal scoring vocabulary. Unknown nonempty source types map to `other`; only absent types remain `unknown`.
- A process-wide sliding-window limiter allows at most 60 outgoing API requests per minute, including retries, and waits when full. At most two sessions perform retrieval concurrently. Each user may submit at most 10 external-search submissions per 24 hours; this prototype quota is process-local and resets on restart.
- Search results may be cached only in process memory with bounded TTL/LRU storage for all four sources; never persist query or response cache data to disk or the database. Do not cache failures.
- `SOURCE_CACHE_ENABLED` controls the in-memory source-search cache and defaults to `true`.
- A title-only passage is weak evidence: apply the minimum relevance threshold to its raw score, then halve it for ordering and retain the `title_only` flag. A title-only work that passes the raw threshold may be shown with a warning, but Phase 5 must refuse verdicts based only on title-only evidence.
- Passage embedding prefilters by lexical match to at most `RETRIEVAL_MAX_PASSAGES_TO_EMBED` (default 40), retaining the best passage of any high-title-match work, Semantic Scholar snippet work, and OpenAlex-semantic work. Embeddings truncate to 128 tokens; passages are limited to 600 characters.
- Every endpoint: authentication, ownership check, Pydantic validation, rate limit where abusable.
- Errors return generic messages; details go to logs.
