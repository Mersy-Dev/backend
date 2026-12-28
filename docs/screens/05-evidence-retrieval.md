# Screen 5: Evidence Retrieval
**Route:** part of `/results/[id]` **Task:** P4-14

## Contents
- Processing step 2 is a real retrieval step when external search was requested. During processing it reports live counts such as `Searched 2 of 5 claims`; before claims are available it says it is waiting for claim extraction.
- Without an opt-in request and without retrieval statuses, the step says `Skipped: external search was not requested`. When search is active, the step uses a determinate progress bar with real claim counts and a spinner only while claims are retrieving.
- Each checkworthy claim owns a collapsed card with a text status: waiting, searching, a real source count, no sources found, not searched, or search could not be completed.
- Expanding a claim reveals its source sentence, context, Google Scholar link, and a visually connected **Evidence for claim N** block. Evidence cards cannot be confused with another claim's results.
- The first ten claims are eligible for retrieval. Once those searches have been attempted, a single notice explains how many later claims were extracted but not searched; capped cards show only the **Not searched** chip.
- Retrieved sources appear in the claim's expanded evidence block. Each card shows title, up to three authors, venue/year, a safe HTTP(S) source link, a quoted plain-text passage, qualitative topic match, a qualitative source note without numeric score components, duplicate-source information, and textual warning badges.
- Each checkworthy claim includes a browser-built Google Scholar search link and clarifies that VerifAI does not send anything to Google; skipped sentences have no such link.
- Expanded evidence blocks show skeletons only while the evidence request is pending. Retryable errors remain visible.

## Behaviour
- The page polls session state and actual claim statuses while processing; it does not invent progress.
- Polling stops on `completed` or `failed`, with a two-minute limit normally and four minutes when search was requested.
- Search results are plain text. Links are limited to HTTP(S), opened in a new tab with `noopener noreferrer`. No numeric scores or verification outcomes are shown.
- Topic match describes wording overlap only; it does not mean a passage supports or contradicts a claim. Its thresholds are drafts.
- Step 3 remains marked as coming in a later phase. Step 4 reports reference-check state independently and does not invent progress.

## Acceptance
- Students can see whether source search was requested, live per-claim progress, available evidence, limitations and failures without seeing a verdict.
