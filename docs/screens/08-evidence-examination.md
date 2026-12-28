# Screen 8: Evidence Examination
**Route:** evidence cards within `/results/[id]` in Phase 4; detailed examination remains planned **Task:** P5-10

## Available in Phase 4
- Each checkworthy claim is a collapsed, numbered card that owns its evidence. Expanding it reveals the source sentence/context, the manual Google Scholar link, and a visually connected evidence block headed **Evidence for claim N**.
- The results summary has source-status filters and ten-claim pagination. A single disclosure explains the per-submission search limit.
- Cards display source title, up to three authors then `et al.`, venue/year, an HTTP(S)-only source link, the relevant passage as plain text, a qualitative topic-match label, source note without numeric score components, duplicate-source details and text warning badges for retraction, title-only metadata, preprints and citation-hint matches.
- Topic-match labels describe wording overlap, not whether a passage supports or contradicts the claim. Their thresholds are drafts. Raw relevance, embedding and credibility numbers and internal flags such as unknown work type or missing citation count are not shown.
- Each evidence card names its claim. A neutral topic-match note appears in the evidence block.
- Loading skeletons appear only while evidence retrieval is pending, use a reduced-motion-safe pulse, and expose busy state accessibly.

## Still planned for Phase 5 (P5-10)
- A dedicated evidence examination view with a fuller metadata layout and evaluated explanation of each passage's relationship to a claim.
- No passage-to-claim verdict or explanation is available in the current screen.

## Principle
Students should be able to inspect untrusted source content transparently; all titles, abstracts and passages remain plain text and must not be interpreted as HTML.
