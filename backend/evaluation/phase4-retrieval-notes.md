# Phase 4 Retrieval Notes

**Informal observations only - NOT accuracy results.**

- Generic topical papers can rank above claim-specific sources because ranking measures wording overlap, not whether a passage addresses the claim.
- Crossref records often lack abstracts, so DOI-based OpenAlex enrichment is useful before passage extraction.
- Searching with a claim's own words can bias retrieval toward sources that appear to agree and under-retrieve contradicting sources.
- Abstracts rarely contain exact dates or names, so many specific claims may still end with insufficient evidence.
- The manual probe is tiny and mostly unlabelled; it guides tuning only and cannot establish retrieval quality.
- The per-passage top-five could contain several passages from one paper. The pipeline now groups by DOI (or normalized title/year), ranks works by their best passage, and stores one evidence row per work; a second non-overlapping abstract passage is kept only when it scores within 90% of the best, with a two-passage maximum.
- Query vocabulary was mismatched: quoted generic phrases such as `"Dartmouth Conference"` could exclude works using titles such as “Dartmouth Summer Research Project” or “Dartmouth workshop.” Core queries now omit generic event nouns and use separate generic-noun and natural-language variants.
- Baseline DOI diagnosis: `10.22989/jsts.2023.23.3.2` was never returned by any source. `10.1109/mahc.2010.44` was returned by Crossref's keyword query, survived merge with an abstract and two passages, and ranked third at 0.6773.
- After query/work changes, `10.22989/jsts.2023.23.3.2` was still never returned. The other labelled DOI was returned by Crossref's generic query, but had no abstract, produced one title-only passage, scored 0.2676 (below the draft 0.30 threshold), and did not receive a work rank. These are probe observations, not accuracy findings.
- Before-change per-claim stage timings (seconds; source-search totals are sums of overlapping calls): claim 1 `0.782` query, `11.114` source, `1.755` enrichment, `1.523` extraction, `31.064` cold embedding, `1.595` other ranking, `41.730` total; claims 2-5 totals were `13.434`, `18.918`, `20.062`, and `14.425`. The cold embedding call and source searches were the two largest baseline costs.
- The parallel after-diagnosis reported a 21.222-second session embedding warm-up. Per-claim totals were `27.112`, `35.537`, `54.850`, `45.701`, and `44.117` seconds; warm embedding-call wall times were `9.935`, `15.247`, `31.982`, `16.066`, and `26.045` seconds. Per-claim source-search sums were `35.482`, `36.237`, `36.872`, `48.039`, and `33.913` seconds and overlap both within and across claims, so they are not session wall times.
- The sequential after-probe wall times were `37.051`, `18.964`, `25.647`, `32.515`, and `22.687` seconds. The before/after runs use live APIs and can vary with source latency and cache state; the concurrent diagnosis also includes embedding-lock contention. Do not treat these timings as a performance guarantee or accuracy result.
- Follow-up title-only diagnosis after the regression fix: in the sequential run, DOI `10.1109/mahc.2010.44` was enriched with an abstract and ranked sixth, so it remained outside the top five. In the parallel run it lacked an abstract, passed the raw relevance threshold as a title-only passage, and ranked sixteenth; it was no longer discarded at the threshold. These live API responses can vary by run. Phase 5 must not derive a verdict solely from title-only evidence.
- OpenAlex semantic search returned results for the Dartmouth claim but did **not** return DOI `10.22989/jsts.2023.23.3.2`; the DOI was never returned by any source in the follow-up diagnosis. Semantic retrieval therefore did not resolve the vocabulary mismatch for this labelled record.
- Follow-up sequential probe wall times were `31.451`, `15.247`, `16.890`, `24.098`, and `20.187` seconds. Diagnosis totals were `41.511`, `16.188`, `28.797`, `18.489`, and `17.387` seconds; these runs include separate network/cache conditions. The first sequential diagnosis had a `21.725` second cold embedding call; subsequent warm calls were `1.556` to `2.378` seconds. The parallel diagnosis measured a `13.461` second embedding warm-up, with per-claim totals `20.659`, `26.843`, `32.626`, `29.225`, and `29.043` seconds.
- Follow-up source-search sums were `23.267` to `30.389` seconds per claim sequentially and `30.342` to `36.954` seconds per claim in the parallel diagnosis; these are sums of overlapping variant calls, not wall time. Individual source query times and cache outcomes are in `retrieval_probe_diagnosis_after3.txt`. Source latency and the cold embedding load remained the largest measured costs; warm embedding time fell to roughly `1.6` to `4.4` seconds in diagnosis runs.
- The post-change probe extracted `187` to `312` passages per claim before prefiltering and embedded `40` or `43` after prefiltering; counts above 40 preserve the best passage of each high-title-match work. OpenAlex reported per-claim costs of `$0.0040` to `$0.0042` sequentially and `$0.0030` to `$0.0040` in the parallel run. These are only the API's reported `meta.cost_usd`, not a complete service-cost estimate.
- In `retrieval_probe_after3.txt`, the five top-five lists contain distinct works. The files are tuning observations, not retrieval accuracy results.
- The next probe adds Semantic Scholar snippet search and protects snippet/OpenAlex-semantic work passages from lexical prefilter removal. In this live run the unauthenticated Semantic Scholar snippet request failed safely for all five claims (`source_unavailable`), so zero snippet works were returned and zero received a DOI; mocked tests cover the snippet response and one batched CorpusId metadata lookup. No labelled DOI was removed by the prefilter.
- The Dartmouth OpenAlex semantic query alone returned 10 results. Its first ten titles are recorded under `openalex_semantic` in `retrieval_probe_diagnosis_after4.txt`; it returned `10.1109/mahc.2010.44`, which also appeared in Crossref's generic query. That DOI had an abstract and two passages, survived the prefilter, and ranked sixth as a work (outside the top five). `10.22989/jsts.2023.23.3.2` was still never returned by any source, including OpenAlex semantic search.
- Current sequential diagnosis totals (seconds) were `40.503`, `15.415`, `22.934`, `29.087`, and `26.705`; stage order below is query building / summed source calls / enrichment / passage extraction / embedding / ranking excluding embedding. Values were: claim 1 `1.139 / 49.316 / 0.219 / 2.179 / 14.548 / 0.775`; claim 2 `0.008 / 36.016 / 0.029 / 1.557 / 1.246 / 0.468`; claim 3 `0.010 / 42.391 / 0.033 / 1.930 / 1.571 / 0.487`; claim 4 `0.008 / 48.444 / 0.027 / 2.880 / 2.052 / 0.684`; claim 5 `0.008 / 55.127 / 0.064 / 2.198 / 1.894 / 0.587`. Summed source calls overlap because variants run concurrently.
- Current parallel diagnosis had an `11.650` second session warm-up; per-claim totals were `35.182`, `31.279`, `40.375`, `33.747`, and `26.815` seconds, with embedding calls of `5.531`, `2.785`, `7.239`, `5.036`, and `2.090` seconds. These calls contend on the shared embedding lock; source call sums also overlap across queries and claims. Full stage breakdowns and costs are in `retrieval_probe_diagnosis_after4_parallel.txt`.
- Passage counts in the current sequential diagnosis ranged from `179` to `285` before prefiltering and `44` to `50` afterward; the parallel run ranged from `91` to `285` before and `40` to `50` after. Extra passages above the configured 40 preserve protected or high-title-match works. OpenAlex reported `$0.0040` per claim in the sequential diagnosis and `$0.0020` to `$0.0040` in the parallel run.
- A controlled isolated API check measured a `15.339` second startup warm-up; the first opted-in request after it completed took `28.425` seconds total, with `1.517` seconds in its embedding batch. With startup warm-up disabled, the first request took `30.945` seconds total, including an `11.823` second cold session-fallback load and a `2.005` second ranking embedding batch. Each run used one synthetic claim and a temporary account/database, which were deleted afterward; these live-network timings are observations, not guarantees.

- Semantic Scholar snippet search is controlled by the private API key. With no
  key configured, the system skips snippet/paper calls and must not report
  unauthenticated results. When configured, paper search, snippet search and
  the CorpusId batch lookup share one three-second elapsed-time budget per
  claim, including limiter/throttle waits, retry wait and request time.
- Before the bounded retry fix, paper search could exhaust its 429 retry and
  still proceed to the separate snippet endpoint; the session circuit only
  observed the error after the combined source function returned. The client
  now stops after an exhausted paper-search retry, allowing the session-level
  breaker to open before any second endpoint request. The breaker is shared by
  claims in `process_session`; direct probe calls only share it when explicitly
  passed to `retrieve_for_claim`.
- In the corrected sequential five-claim rerun, Claim 1's failed Semantic
  Scholar request opened the shared session circuit. Claims 2-5 therefore made
  zero outgoing Semantic Scholar requests; this was not evidence that the key
  was missing. Empty key/core query and cache-hit paths can also skip requests
  in other runs.
- One isolated client call for the Dartmouth snippet query was attempted after
  a five-second delay. It ended without an HTTP status, so no response shape
  or real-shape fixture could be recorded; the parser was not changed further.
  The Semantic Scholar live-shape part of P4-19 is parked pending a successful
  response. The existing snippet fixture remains synthetic and is not evidence
  of the live response contract.
- The official Semantic Scholar Graph API specification describes the snippet
  endpoint's `fields` value as selecting subfields under `snippet`; paper info
  and score are always returned. The implementation sends the literal field
  value `snippet.text`, which requests the passage text and does not request
  removal of paper fields. The actual live schema is still unverified.
- Source request diagnostics now keep safe numeric durations, attempts,
  status codes, back-off totals and a whitelisted OpenAlex error category.
  They do not retain response bodies, headers, query strings, keys or contact
  details. OpenAlex currently maps 429 into its budget failure path and blocks
  remaining OpenAlex calls for that claim; a safe body category distinguishes
  rate-limit wording from budget wording when available.
- Cut-off source and enrichment workers are not synchronously joined when a
  claim budget expires. Their HTTP requests inherit the absolute deadline,
  and request timeouts are recalculated after limiter/throttle waits. The
  retrieval function therefore does not wait for cut-off workers to finish.
- Sequential five-claim rerun after these changes (fusion off): Semantic
  Scholar had one request/attempt for Claim 1, no HTTP status, and 1.145
  seconds added; its session circuit opened on the network failure. Claims 2-5
  made zero requests because that shared circuit was open. No source queries
  were cut off. OpenAlex semantic returned HTTP 200 on all five claims, with
  start-to-start gaps of 29.121, 13.769, 16.669 and 21.678 seconds after the
  first request. No `meta.cost_usd` values were observed in that run.
- The five full retrieval wall times were 30.792, 13.754, 16.389, 21.169 and
  16.752 seconds. `retrieve_for_claim` does not synchronously wait for
  cut-off source workers (`shutdown(wait=False)`); the over-20-second totals
  were not caused by waiting for cut-off workers. The 20-second timer bounds
  source-search waiting, not all subsequent passage ranking/embedding work.
- The earlier OpenAlex semantic 429 was not reproduced in the rerun, and its
  body was not retained by the prior request helper, so its original
  rate-limit-versus-budget wording cannot be recovered. The current rerun
  observed no 429; its cumulative reported `meta.cost_usd` was zero.
- OpenAlex response-shape check with the project client (one Dartmouth
  keyword request and one semantic request): both returned HTTP 200 and a
  `meta` object. The keyword meta keys were `cost_usd`, `count`,
  `db_response_time_ms`, `groups_count`, `page`, `per_page`, and `x_query`;
  semantic meta omitted `x_query`. Both numeric `cost_usd` values were
  `0.001`. The query value itself was not logged or saved.
- The previous five-claim `0.0000` was not evidence of zero spend. The
  diagnostic accumulator began at `0.0` and only changed when a numeric
  `meta.cost_usd` observation arrived, so missing observations and a true zero
  were indistinguishable. It now starts unavailable and the probe prints
  `cost unavailable` unless a numeric value was observed. The live checks
  confirm the project parser reads the current `meta.cost_usd` field.
- Latest five-claim sequential run, rank fusion off and snippets explicitly
  disabled. Timings are seconds; source search is phase wall time, not the sum
  of overlapping individual API requests. Totals also include query-building,
  merge and orchestration overhead. Each claim had zero cut-off source queries.

  | Claim | Source search | Enrichment | Passage extraction | Embedding | Ranking | Total wall | OpenAlex cost |
  | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
  | 1 | 8.805 | 0.001 | 1.684 | 21.607 | 0.652 | 35.558 | 0.0030 |
  | 2 | 11.349 | 0.024 | 0.929 | 1.197 | 0.473 | 15.215 | 0.0030 |
  | 3 | 6.962 | 1.886 | 7.072 | 1.719 | 0.819 | 23.299 | 0.0031 |
  | 4 | 9.442 | 1.177 | 2.914 | 1.791 | 0.837 | 18.973 | 0.0041 |
  | 5 | 7.681 | 1.396 | 2.110 | 1.679 | 0.833 | 15.928 | 0.0031 |

- In that run, Claim 1 exceeded 20 seconds because its first embedding batch
  was cold (21.607 seconds); Claim 3 exceeded 20 seconds with a 7.072-second
  passage-extraction stage plus the other stages. The 20-second limit bounds
  source search, not total claim work; no claim was delayed by waiting for a
  cut-off worker.
- Semantic Scholar snippet requests are now disabled by default via
  `SEMANTIC_SCHOLAR_SNIPPETS_ENABLED=false`. The paper-search path remains
  separately key-gated. Snippet shape validation remains parked; no live
  snippet response was obtained.
- Evidence cards distinguish abstract passages, title-only passages and
  full-text snippets. Missing full-text section names are omitted rather than
  invented.

## Before5 source-budget cut-offs
- Claim 1: 7 source queries started, 6 finished and 1 was cut off at about 20
  seconds by the per-claim source-search budget. The pending variant was
  `openalex/semantic`; its individual call was slow at 40.580 seconds in the
  recorded run.
- Claim 2: 7 queries started, 6 finished and 1 was cut off at about 20
  seconds by the same per-claim source-search budget. The pending variant was
  `crossref/keyword`; its call reached 20.204 seconds.
- "Semantic throttle wait" means waiting for the Semantic Scholar minimum
  1.1-second request interval. It is not an OpenAlex semantic endpoint
  throttle; OpenAlex semantic is a separate query variant.

## Passage and rank-fusion observations
- Claims 1 and 2 were compared with rank fusion OFF and ON using normal
  retrieval, top 5, and 300-character passage excerpts.
- For Claim 1, the live rerun showed the same top five with fusion OFF and ON.
  Several passages state the claim's Dartmouth/1956 founding history, while
  the general AI and Turing-history passages are only related.
- For Claim 2, the live rerun placed a passage that says Alan Turing earlier
  introduced the concept of machine thinking at rank 1, but it did not say
  Turing coined the term. Passages saying John McCarthy coined "Artificial
  Intelligence" contradicted the claim. Rank fusion changed ranks 4 and 5 in
  the live rerun but left the McCarthy passage in the top five.
- Rank-fusion stays OFF (`retrieval_rank_fusion=false`) as DRAFT and is not
  validated. Fusion can favour wording that repeats claim terms and therefore
  displace evidence that is contradicting or less wording-overlap aligned.
- The earlier rank-fusion probe moved labelled DOI
  `10.1109/mahc.2010.44` to rank 1. A separate live rerun produced the same
  top five with fusion OFF and ON, showing live-result variability rather than
  a stable fusion effect.

## Semantic Scholar and abandoned-work follow-up
- Live keyed snippet calls returned one 429, one 200 and one 429 in the earlier
  isolated run. The 200 response returned 10 items and none were reported with a
  CorpusId, so no CorpusId DOI batch lookup ran.
- The parser now accepts both CorpusId and paper/DOI snippet identities, plus
  snippet kind and section fields. It no longer requires a CorpusId for a valid
  snippet record.
- Semantic Scholar snippet, paper and batch calls share the process source
  limiter and the 1.1-second Semantic Scholar throttle. A 429 permits one retry
  capped at 2 seconds before the session circuit opens.
- Source requests now receive the remaining claim deadline. Retries stop when
  the 20-second claim budget cannot accommodate the back-off or request timeout,
  and executor shutdown does not synchronously wait for cut-off workers. Each
  HTTP request retains its own deadline-aware timeout.
