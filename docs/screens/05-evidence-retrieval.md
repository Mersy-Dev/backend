# Screen 5: Evidence Retrieval
**Route:** part of `/results/[id]` **Task:** P4-14

## Contents
- Processing step 2 is a real retrieval step when external search was requested. During processing it reports live counts such as `Searched 2 of 5 claims`; before claims are available it says it is waiting for claim extraction.
- Without an opt-in request and without retrieval statuses, the step says `Skipped: external search was not requested`.
- Each checkworthy claim shows its search status: the number of possibly relevant sources found, no results, a safe failure message, or that it was not searched under the per-submission limit.
- Retrieved sources appear in a collapsible list. Each card shows title, up to three authors, venue/year, a safe HTTP(S) source link, a quoted plain-text passage, qualitative topic match, a qualitative source note without numeric score components, duplicate-source information, and textual warning badges.
- Each checkworthy claim includes a browser-built Google Scholar search link and clarifies that VerifAI does not send anything to Google; skipped sentences have no such link.
- Evidence loading, retryable errors, and empty states are visible. A neutral note clarifies that source retrieval does not determine the relationship between the source and claim.

## Behaviour
- The page polls session state and actual claim statuses while processing; it does not invent progress.
- Polling stops on `completed` or `failed`, with a two-minute limit normally and four minutes when search was requested.
- Search results are plain text. Links are limited to HTTP(S), opened in a new tab with `noopener noreferrer`. No numeric scores or verification outcomes are shown.
- Topic match describes wording overlap only; it does not mean a passage supports or contradicts a claim. Its thresholds are drafts.
- Steps 3 and 4 remain marked as coming in a later phase.

## Acceptance
- Students can see whether source search was requested, live per-claim progress, available evidence, limitations and failures without seeing a verdict.
