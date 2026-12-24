# Verification Pipeline

## Flow
1. Submit sanitized text and save the session as `pending`. `search_external_sources` defaults to `false`.
2. FastAPI schedules `process_session` as a background task. It uses its own database session and atomically changes only a `pending` session to `processing`.
3. Extract claims with spaCy, including non-checkworthy sentences, and persist them in source order with status `extracted`.
4. When external search is false, make no source or embedding calls; leave all claims `extracted` and complete the session.
5. When explicitly true, process checkworthy claims in position order, up to `MAX_CLAIMS_RETRIEVAL` (default 10) and the session retrieval budget (default 120 seconds). At most three claims run concurrently; claim statuses and evidence are persisted in original claim order. Claims beyond either boundary remain `extracted`. Transition a claim through `retrieving`, then to `retrieved`, `no_evidence`, or `failed`.
6. When enabled, warm the embedding model in a non-blocking background thread during startup; retain session-start warm-up as a fallback. For each claim, build up to three claim-derived query variants: a core keyword query with only proper-name and fixed-concept phrases quoted, a generic-noun query with terms unquoted, and the natural query. Crossref and OpenAlex receive all three; OpenAlex also receives one full-sentence semantic query unless `OPENALEX_SEMANTIC_ENABLED=false`; Semantic Scholar and Europe PMC receive only the core keyword query. Query variants run concurrently under the existing request and source throttles and are bounded to 10 records each.
7. Merge duplicate records. Before passage extraction, rank merged records missing abstracts by lexical title relevance, then collect up to 40 distinct valid DOIs and request metadata in at most two parameterized OpenAlex batches of 20. Fill only missing abstract, venue, citation-count and type fields. Use the shared HTTP helper, rate limiter, and process-local cache; skip enrichment when little claim budget remains and continue without enrichment on errors. OpenAlex budget/key errors stop its remaining requests for that claim while other sources continue.
   Semantic Scholar snippet, paper and CorpusId batch requests share the source limiter and 1.1-second throttle. A 429 allows one bounded retry; the session circuit opens only after the retry is exhausted or for an unretried 5xx/network/timeout trigger.
8. Extract passages and rank them by draft topic overlap. Group passages by merged work identity (validated DOI, otherwise normalized title and year), keep the best passage per work, and allow at most one non-overlapping second passage when its score is at least 90% of the best. Return and persist the top five distinct works with work ranks and attach source credibility and citation-hint metadata. A retrieval or embedding failure marks only that claim `failed`; extraction failure marks the session `failed`.
9. On application startup, mark leftover `processing` sessions as `failed`; warm the spaCy model without preventing startup if loading fails.
10. Later phases add NLI per (passage, claim), aggregation and abstention, and reference validation.
11. The frontend polls and displays real retrieval progress, per-claim statuses, topic-match labels and the evidence disclaimer.
12. In parallel, reference extraction records a bounded local reference list and in-text markers. It makes no external requests unless `check_references=true`. When opted in, one bounded reference worker pool checks up to 30 references, with Crossref and OpenAlex isolated by source and a 10-second per-reference limit.

**Privacy and opt-in:** External searches run only for submissions with `search_external_sources=true`; the default path makes zero external requests. Short search phrases derive from a single claim, never the full submission or account/session identifiers. When enabled, OpenAlex semantic search additionally sends the full claim sentence. If search results lack abstracts, validated DOI identifiers of those returned records may also be sent to OpenAlex for enrichment. The `/verify` and `/profile` notices disclose these data flows; external services may retain their own logs. Keep the optional OpenAlex API key only in private `.env` configuration, do not log request URLs, and report budget cost as a number only.

**Resource protections:** At most 60 outgoing API requests per minute are allowed process-wide (including retries); calls wait rather than fail when the limit is reached. A bounded semaphore limits concurrent retrieval sessions to two, and a per-session worker pool limits concurrent claims to three. Embedding calls are serialized around the shared model. Each user may submit at most 10 opt-in external-search submissions per 24 hours; this in-memory prototype quota resets on process restart. The session retrieval budget is shared across warm-up and that session's claims.

## Source coverage and routing
For each opted-in checkworthy claim, query Crossref and OpenAlex; optionally run OpenAlex semantic search once with the claim sentence (enabled by default and switchable through `OPENALEX_SEMANTIC_ENABLED`); search Semantic Scholar snippets with the core query under its 1.1-second throttle, and include its broader paper-search endpoint only when an API key is configured; query Europe PMC only when `is_biomedical(claim_text, subject)` returns true. For snippet results, perform one CorpusId batch metadata lookup per claim. Snippet works with unresolved metadata use unknown credibility, and the best snippet and OpenAlex-semantic passage per work survive lexical prefiltering. Semantic search has a cost implication; record OpenAlex's numeric `meta.cost_usd` when available. This keyword/subject routing rule is a heuristic to evaluate and tune in Phase 8.

Use a core keyword query for Semantic Scholar and Europe PMC, and the core, generic-noun, and natural query variants for Crossref and OpenAlex. The query builder does not quote or require the generic nouns `conference`, `workshop`, `symposium`, `summit`, `meeting`, `project`, `programme`, `program`, `study`, `paper`, `report`, `event`, `initiative`, and `department`; it quotes only multi-word proper names and fixed concept phrases, after stripping quote characters supplied in the claim. Each search requests up to 10 records; after merging and optional DOI enrichment, passage candidates are lexically prefiltered to 40 by default, with the best passage retained for any high-title-match work, then ranked and grouped to distinct works before the top-five cut.

| Source | Abstract | DOI | Venue | Citation count | Retraction status |
| --- | --- | --- | --- | --- | --- |
| Crossref | Optional JATS text, safely stripped | If reported and valid | Container title | `is-referenced-by-count` | Retraction update when reported; otherwise unknown |
| OpenAlex | Optional inverted-index text, reconstructed | If reported and valid | Primary-location source | `cited_by_count` | `is_retracted` field |
| Semantic Scholar | Optional abstract; snippets are separately searched passages | Validated `externalIds.DOI` (including CorpusId batch metadata for snippets) | `venue` | `citationCount` | Not provided by this API; `False` means no reported flag, not verified non-retraction |
| Europe PMC | Optional HTML text, safely stripped | If reported and valid | `journalTitle` | `citedByCount` | Retraction-type entries in `pubTypeList` |

Titles, abstracts, and metadata from every source remain untrusted data. A source field being absent does not establish a negative fact.

## Passage ranking (used in the opt-in retrieval pipeline)
`ml/embedding_model.py` lazily loads the fixed model revision; optional background startup warm-up is non-blocking and session-start warm-up remains a fallback. Claim and passage embeddings are computed in memory in one batch per claim and concurrent model calls are serialized. Passage inputs are capped at 600 characters and the model sequence length is 128 tokens. The lexical score is the fraction of unique claim content lemmas found in a passage; stopwords are excluded, while numbers and years count. The draft topic-match formula is `clip(0.7 * cosine_similarity + 0.3 * lexical_score, 0, 1)`. It measures wording overlap only, not whether the passage supports or contradicts a claim. A `title_only` passage must pass the draft `0.30` threshold on its raw relevance; the score is then halved for ordering and the item carries a `title_only` flag. Thus relevant title-only records are retained with a warning, but Phase 5 must refuse verdicts based only on them. Normalized duplicates are collapsed, and the best passage per work is retained; a second non-overlapping passage is allowed only within 90% of the best, with a maximum of two per work. The stable top five works are returned. The weights, threshold, token cap and prefilter are unvalidated and must be tuned and evaluated in Phase 8. No vectors are persisted.

`RETRIEVAL_RANK_FUSION=false` is a DRAFT experiment setting. When enabled,
it can re-rank the relevance-ranked works with reciprocal rank fusion against
a source-agreement rank derived from the work's best position in any query and
the number of distinct queries that returned it. It is disabled by default and
is not evidence that a ranking change is accurate.

## Passage extraction
Abstracts are split with the shared spaCy pipeline into sliding windows of up to two sentences, with stride one. Abstract-derived passages are capped at 600 characters and those shorter than 30 characters are dropped. If there is no abstract, a non-empty source title may be returned as a `title_only` passage (it may be shorter than 30 characters). Such title-only passages are weak evidence: Phase 5 must never base a Supported or Contradicted verdict on them alone.

## Source credibility scoring (draft heuristic; tune and evaluate in Phase 8)

The score is an internal ranking aid, **not a probability that a claim is true**. Always return a plain-language reason and flags with the score.

| Work type | Base score |
| --- | ---: |
| Journal article | 0.70 |
| Proceedings or conference | 0.65 |
| Book or book chapter | 0.60 |
| Report or dissertation | 0.50 |
| Preprint or posted content | 0.40 |
| Dataset, other, or unknown | 0.30 |

Add 0.05 for a DOI and 0.05 for a venue when present. Add a citation-count bonus of `min(0.10, 0.10 * ln(1 + cited_by_count) / ln(1001))`; zero citations add nothing. Cap the final score at 1.0. A source reported as retracted scores 0.0 and receives the `retracted` flag. Missing fields add flags. Do not penalize old publications and do not use publication recency.

## Search cache
Successful search results from all four sources, including valid empty results, and successful batched DOI lookups may be cached in process memory for one hour, with a 256-entry least-recently-used limit per cache. `SOURCE_CACHE_ENABLED` defaults to `true` and bypasses the cache when disabled. Errors are not cached. The cache is thread-safe and is never persisted to disk or the database.

## Aggregation principles
- Weight evidence by relevance and credibility.
- Conflicting evidence lowers certainty and is shown to the student.
- Prefer `insufficient` over a weak verdict.
- Metadata-only or abstract-only evidence cannot support strong verdicts about details not in the abstract.

## Failure behaviour
Source API down: continue with other sources. No passage above the retrieval threshold: claim `no_evidence` (not a verdict that the claim is false). Model error: claim `failed`, session continues. Extraction/pipeline-level failure: session `failed` with a safe message.
