# Decisions and Open Questions

## Decided
| ID | Decision | Reason |
| --- | --- | --- |
| D-01 | Project title is fixed: "Design and Development of an AI-Powered System for Verifying AI-Generated Academic Information among University Students" | Cybersecurity is a component, not part of the title |
| D-02 | Three claim outcomes only: Supported, Contradicted, Insufficient evidence | Matches NLI entailment, contradiction, neutral |
| D-03 | Three reference outcomes only: Matched, Partially matched, Not located | "Not located" does not prove fabrication |
| D-04 | Pretrained models first; fine-tune only if evaluation justifies it | Feasibility |
| D-05 | Backend: FastAPI + SQLAlchemy; frontend: Next.js + TypeScript + Tailwind | Developer's existing skills |
| D-06 | Auth: JWT bearer + Argon2 | Security baseline |
| D-07 | Database access via SQLAlchemy and `DATABASE_URL` only, no database-specific SQL | Keeps SQLite/MySQL/PostgreSQL swappable |
| D-08 | Text submission first; document upload deferred | Reduces early attack surface and scope |
| D-09 | Do not show numeric confidence unless calibrated | Model confidence is not probability of truth |
| D-10 | JWT stored in an httpOnly cookie set by Next.js route handlers; browser calls the backend through a Next.js proxy | Keeps the token inaccessible to browser JavaScript. The backend sees requests from the Next.js server, so per-IP rate limiting needs `X-Forwarded-For` support before deployment (SEC-07) |
| D-11 | SQLite is the final database. No separate vector database; embeddings are computed per request and compared in memory. A persistent vector store is added only if Phase 8 evaluation shows a need. | Avoids persistent vector infrastructure unless evaluation justifies it |
| D-12 | External source search is opt-in per submission; short claim-derived phrases (never the full submission, account details or identifiers) are sent to Crossref, OpenAlex, Semantic Scholar and Europe PMC. When enabled, OpenAlex semantic search also receives the claim sentence, and validated DOIs from returned records may be sent for abstract enrichment. Students must be told this before retrieval is enabled. | Makes claim-derived data disclosure transparent before external retrieval is activated |
| D-13 | Google Scholar is not queried programmatically (no official API; scraping conflicts with its terms). Students get a manual link instead. | Allows independent follow-up without VerifAI collecting or sending claim text to Google |
| D-14 | OpenAlex semantic search sends the claim sentence; its optional key is kept only in private `.env` configuration, and budget exhaustion degrades gracefully to other sources. | Enables semantic retrieval for vocabulary mismatch while disclosing the wider data sent and avoiding retrieval-wide failure when OpenAlex is unavailable |
| D-15 | `retrieval_rank_fusion` remains a DRAFT setting, default `False`; reciprocal rank fusion can be evaluated using passage judgements but is not enabled by default. | Passage inspection shows fusion favours works that repeat the claim's own wording and can displace contradicting evidence; the live claims 1 and 2 comparison also showed rank instability, so fusion is not validated and remains OFF |
| D-16 (PROPOSED) | DeBERTa-v3-base-mnli-fever-anli is the conditional recommendation for the next model evaluation; no final choice is made until weights can run and measurements are complete. | Card facts: 184,424,963 parameters, MIT licence, 351.79 MiB safetensors download, 512-token maximum. No SciFact or judged-passage numbers were produced because pinned downloads failed in this environment. |
| D-17 (PROPOSED) | Reference verification uses a separate opt-in. DRAFT settings are title similarity 0.85, first-author surname similarity 0.50, partial-candidate floor 0.50 and venue similarity 0.80. Comparison normalizes case, punctuation, diacritics, HTML entities/markup, `&`/`and`, and main-title/subtitle variants; candidate selection scores title, first author and year and deduplicates cross-source copies. Matched requires title, first author and exact year agreement plus DOI agreement when supplied; a one-year difference remains partial to preserve the existing wrong-year check. Venue differences alone are informational and do not downgrade a match. A DOI whose cited-title similarity is below 0.50 is Not located with `doi_points_to_different_work` and the found record retained. | Thresholds remain tuning rules until Phase 8 evidence. The constructed probe diagnoses bad initial gold-record selection, not a calibrated false-partial rate. |
| D-18 | Reference checking is an independent, default-off submission opt-in. Its results use plain-language status labels and field comparisons without similarity scores; not-located results do not establish misconduct. | Separates consent for reference metadata lookups from claim evidence search and keeps the display focused on source inspection rather than numeric confidence. |
| D-19 | Results organize evidence inside its owning claim, with ten-claim pagination, real-data summary filters, collapsed claim details, and request-backed loading states. When the references endpoint has no list entries, claim-level citation markers may explain citations without a reference-list entry. | Long submissions need scannable, claim-specific evidence; existing API data supports the citation empty state without changing backend scope. |
| D-20 | Standalone pasted titles and section headings are excluded from sentence extraction using a line-format heuristic and retained as not-checked entries with skip reason `title or heading`. | A bounded, schema-free heuristic addresses common pasted-title merges while explicitly protecting terminal punctuation, citation markers, list items, and reference headings; it does not attempt semantic heading detection. |

## Open
| ID | Question | Notes |
| --- | --- | --- |
| Q-03 | Background processing: FastAPI BackgroundTasks or a queue (Celery/RQ)? | BackgroundTasks first |
| Q-04 | Which NLI model: BART-large-MNLI or DeBERTa-MNLI? | Conditional D-16 proposal exists, but the decision remains open until SciFact and judged-passage measurements complete |
| Q-05 | Optional LLM API for claim extraction? | Only if spaCy approach is insufficient; treat output as untrusted. Deeper decomposition of the Dartmouth example's fourth claim ("The Dartmouth Conference took place in 1956") is a future improvement, not part of the rules-only extractor. |
| Q-06 | Report format: PDF, HTML print view, or both? | Phase 7 |

## Resolved questions
| ID | Resolution |
| --- | --- |
| Q-01 | SQLite is the final database; embeddings are compared in memory, with any persistent vector store deferred unless Phase 8 evaluation shows a need (D-11). |
