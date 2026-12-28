# Phase 4: Academic Evidence Retrieval

**Status: retrieval v1 frozen.** No Phase 5 or retrieval feature work is started by this handoff.

**Goal:** For each claim, retrieve and rank relevant evidence passages from credible academic sources, with metadata and links.

```powershell
pip install sentence-transformers httpx
```
Set optional `CONTACT_EMAIL` only in the private backend `.env` for the Crossref and OpenAlex polite pools. Do not commit the value. Optional `SEMANTIC_SCHOLAR_API_KEY` is also private environment configuration only.
OpenAlex semantic search is enabled by default for opted-in retrieval and sends a full claim sentence; it can be disabled with `OPENALEX_SEMANTIC_ENABLED=false`. Keep `OPENALEX_API_KEY` only in the private backend `.env`; OpenAlex budget/key failures safely disable further OpenAlex requests for that claim while other sources continue.

## Tasks

### P4-01 `EvidenceSource` model
- [x] Add the indexed cascading `claim_id` relationship, source metadata, nullable passage and score fields, and `retrieved_at`; no embedding column.
- [x] Add the read-only `EvidenceSourceOut` schema. Retrieval endpoints are not part of this task.

### P4-02 Crossref client
- [x] Add `services/sources/crossref.py` search and validated DOI lookup using fixed HTTPS URLs and the shared bounded HTTP helper.
### P4-03 OpenAlex client
- [x] Add `services/sources/openalex.py` search and validated DOI lookup, including author/institution metadata and abstract reconstruction.
Both clients sanitize API text, ignore malformed records individually, and use only environment-configured polite-pool contact details. All client tests use mocked HTTP; the manual smoke script is not run by pytest.
### P4-04 Semantic Scholar client
- [x] Add fixed-URL search with bounded parsing, optional `x-api-key` header, and a thread-safe 1.1-second minimum request interval.
- [x] Map publication types and citation counts; this source does not report retraction status.
- [ ] Retrieve Semantic Scholar snippets and resolve metadata with one CorpusId batch per claim. Parked pending live-shape validation; gated by `SEMANTIC_SCHOLAR_SNIPPETS_ENABLED` (default `false`). Paper search remains separately available with its optional key.
### P4-05 Europe PMC client
- [x] Add fixed-URL search with defensive parsing, safe HTML tag stripping, DOI validation, citation counts, and retraction-flag parsing.
- [x] Add the biomedical keyword/subject routing heuristic. The opt-in orchestrator queries Europe PMC only when this heuristic returns `True`; evaluate the heuristic in Phase 8.

### Merging duplicates across sources
- [x] Merge records by validated DOI or normalized title and year; prefer abstracts and citation counts, fill missing source fields, and propagate retraction flags.

### P4-06 Query builder
- [x] Build claim-only core, generic-noun and natural-language queries, remove citation markers into hint records, omit `place` from the idiom `take/took/taken/takes/taking place`, and reuse the lazy spaCy pipeline.

### P4-07 Passage extraction
- [x] Split abstracts into overlapping windows of up to two sentences, cap each passage at 600 characters, and drop abstract windows shorter than 30 characters.
- [x] Use a non-empty title-only passage when an abstract is unavailable (capped at 600 characters); title-only passages are weak evidence and must never alone support a Phase 5 Supported or Contradicted verdict.

### P4-08 Embedding model wrapper
- [x] Add a thread-safe lazy loader for the pinned `sentence-transformers/all-MiniLM-L6-v2` revision; explicitly disable remote code and support a local offline model path.
- [x] Return batched, control-sanitized, L2-normalized NumPy `float32` vectors; ordinary tests inject a fake embedder.

### P4-09 In-memory similarity ranking (no persistent vector store)
- [x] Compute claim and passage embeddings per call and compare in memory. No persistent vector store or database embedding column.

### P4-10 Passage ranking
- [x] Combine cosine similarity and lexical overlap, apply the title-only penalty, remove near-duplicates, and return a stable top K.
- [x] Mark the weights and relevance threshold as draft values to tune and evaluate in Phase 8.

### P4-11 Source credibility scoring
- [x] Add a deterministic rule-based ranking heuristic with a reason and flags. This is not a truth probability; tune and evaluate it in Phase 8. Publication recency is not used.

### P4-12 Caching and rate-limit handling
- [x] Add a process-local, thread-safe TTL/LRU cache for successful source search results, including empty results. Errors are not cached; no cache is persisted. `SOURCE_CACHE_ENABLED` (default `true`) bypasses it when disabled.

### P4-13 Tests
- [x] Mock all external HTTP calls; test routing, parallel orchestration, ranking, malformed data, safe failures, time budgets, opt-in pipeline/API behavior, quotas, and database ownership/cascades.
- [x] Build and run the small manual retrieval probe before and after tuning; its labelled known-claim check is a probe only. Formal Precision@5 evaluation remains in Phase 8.

### P4-14 Frontend: retrieval progress
- [x] Show live retrieval progress and per-claim retrieval statuses; display ranked evidence cards with source notes and safe links (`screens/05-evidence-retrieval.md`).

### P4-15 Privacy notice for third-party queries
- [x] Add an unchecked opt-in and third-party disclosure on `/verify`, repeat the privacy facts and deletion limitation on `/profile`, and handle the daily opt-in quota message.

### Retrieval tuning follow-up
- [x] Map observed OpenAlex and Crossref work types to the internal scoring vocabulary; unknown nonempty types map to `other`.
- [x] Search Crossref and OpenAlex with core-keyword, generic-noun and natural variants; use only the core keyword query for Semantic Scholar and Europe PMC, request up to 10 records per source query, and keep the ranked top five works.
- [x] Prioritize abstract enrichment by lexical relevance of titles and enrich up to 40 validated DOIs in at most two bounded OpenAlex batches, with caching and safe failure behavior.
- [x] Add OpenAlex semantic search for one claim sentence per opted-in claim alongside keyword variants; record numeric API cost when returned.
- [x] Prefilter passages before embedding (default 40, preserving high-title-match works), batch claim and passage embeddings, and truncate model inputs at 128 tokens.
- [x] Warm the embedding model in a non-blocking startup thread with session-start fallback; process source variants concurrently.
- [x] Show per-claim evidence while retrieval is still processing and disclose the claim-sentence semantic query.
- [x] Label score bands as topic match, clarify the limitation, hide internal flags, and provide a manual Google Scholar link without querying Google.
- [x] Diagnose the two labelled DOIs by source-query variant and retrieval stage; retain the before/after manual probe outputs as tuning observations, not accuracy results.
- [x] Group ranked passages by work identity so the top five evidence cards are distinct works; optionally keep one non-overlapping second passage within 90% of the best score.
- [x] Build core-keyword, generic-noun and natural-query variants; use up to three for Crossref/OpenAlex and only core-keyword for Semantic Scholar/Europe PMC.
- [x] Process up to three claims concurrently per session, warm and serialize shared embedding-model use, and persist results in claim order under existing global limits and session budget.
- [x] Confirm the results page progress count includes claims currently being retrieved (`Searched N of M claims`) and renders the backend's one-row-per-work evidence results.
- [ ] P4-16 Neutral query variant for counter-evidence: derive a query that drops the claimed subject or value (for example "who introduced the term artificial intelligence") and search it alongside the claim-based query, to reduce confirmation bias in retrieval.
- [ ] P4-17 Optional cross-encoder re-ranker if the probe or Phase 8 shows ranking is the bottleneck.
- [x] P4-18 Time and cost per claim measurement, including sequential and parallel claim runs and the passage-prefilter count.
- [ ] P4-19 Full-text passage sources: Semantic Scholar snippet search is gated off by default and parked pending successful live response-shape validation; CORE remains not started.
- [ ] P4-20 Resolve the cited paper from citation hints (not started).
- [ ] P4-21 Deferred retrieval follow-up (deferred backlog).
- [ ] P4-22 Deferred retrieval follow-up (deferred backlog).
- [ ] P4-23 Rank-fusion or cross-encoder validation follow-up (deferred backlog).
- [ ] P4-24 Let the student choose which claims to search (backend change).

### P4-25 Results-page usability
- [x] Keep each claim's evidence in its owning card; add summary filters,
  ten-claim pagination, request-backed loading states, and an accurate
  single-notice explanation of the search limit.

Backend retrieval remains disabled by default and is enabled only with `search_external_sources: true` on an individual submission. The frontend exposes the option with the disclosure, including DOI-based abstract lookups. The tiny manual probe is for tuning only; formal known-claim retrieval metrics remain Phase 8 evaluation work.

## Known limitations
- Ranking is topic-overlap based; a high rank does not establish support or contradiction.
- Abstracts rarely hold exact dates, names or numbers, and title-only passages are especially weak.
- Keyword and semantic search miss differently worded papers; for example, the 2023 DOI `10.22989/jsts.2023.23.3.2` was not returned in the before5 probe.
- Live results vary between runs because source responses, caches and network latency vary.
- Semantic Scholar snippets are untested live and disabled by default; CORE is not built.
- Probe and hand-labelled observations are tuning observations only, not accuracy results.

## Acceptance criteria
- With explicit per-submission opt-in, the results page shows actual retrieval progress and ranked evidence metadata; the Dartmouth core query includes `Dartmouth`, `1956`, and `"artificial intelligence"` without requiring the generic event noun `conference` or the idiom noise word `place`.
- Source failures are isolated and safely recorded; a retrieval failure marks that claim `failed` without failing the session.
- No API keys in code or logs.
- External search is disabled by default; `/verify` presents an unchecked opt-in and the third-party disclosure, and `/profile` explains the data and deletion limitations.
- Missing abstracts are enriched by title relevance with up to 40 validated DOI identifiers in no more than two OpenAlex batches within the time budget.
- OpenAlex semantic search sends the claim sentence only when external search is opted into and `OPENALEX_SEMANTIC_ENABLED` is true; API cost is reported numerically when provided.
- OpenAlex `meta.cost_usd` is reported as unavailable when the response has no numeric cost; a missing field is not interpreted as zero spend.
- Semantic Scholar snippet requests require both the private API key and `SEMANTIC_SCHOLAR_SNIPPETS_ENABLED=true`; the setting defaults to false while live-shape validation is parked.
- A title-only result is retained when its raw relevance passes the minimum threshold, then penalized for ordering and flagged; Phase 5 must not use title-only evidence as the basis for a verdict.
- Embedding prefilter count, timing stages, and per-claim OpenAlex cost are included in the manual probe; normal tests remain offline.
- The lexical prefilter preserves the best passage from every Semantic Scholar snippet work and OpenAlex semantic-search work, in addition to high-title-match works.
- A free OpenAlex key provides about USD 1/day (approximately 230 claims/day at current usage, shared by all users); budget exhaustion degrades gracefully to other sources. Title-only evidence that passes the raw relevance threshold may be displayed with a warning, but Phase 5 must not derive a verdict from title-only evidence.
- The top five evidence rows are distinct works, ranked by each work's best passage; a second, non-overlapping passage appears only when it scores within 90% of the best and never raises the per-work maximum above two.
- Up to three claims are processed concurrently while preserving claim-order persistence and existing request/session limits.
- Evidence is rendered as plain text with only HTTP(S) source links; topic match is not a verdict, and no verdict wording or numeric scores are shown.
