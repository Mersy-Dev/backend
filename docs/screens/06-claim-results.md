# Screen 6: Claim Verification Results (central screen)
**Route:** `/results/[id]` when `completed` **Task:** P5-10

## Available in Phase 4
- Checkworthy claim cards include a browser-built "Search this claim on Google Scholar" link. The browser removes citation markers, truncates the claim to 200 characters, and URL-encodes it; skipped sentences do not get a link.
- The link opens Google Scholar directly in a new tab. VerifAI does not query Google or send it data.
- Retrieval status and evidence remain separate from any verification outcome.

**Per claim (`ClaimCard`):** claim text; `StatusBadge` (Supported / Contradicted / Insufficient evidence) with text and icon; plain-language explanation; top supporting or contradicting evidence with source title, author or institution, publication date, link; confidence only if calibrated; "View evidence" button.
**Summary header:** number of claims by outcome; list of claims needing further investigation.
**Rules:** never show an overall "% correct"; show conflicting-evidence notice when applicable; "Insufficient evidence" copy explains it is not the same as "false".
**Acceptance:** each result links to its evidence; no verdict without evidence or an explicit insufficient label.
