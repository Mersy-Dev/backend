# Screen 4: Claim Extraction and Processing
**Route:** `/results/[id]` **Task:** P3-09

## Contents
- The submitted text is plain text. **Original text** is collapsed by default to a three-line preview and expands into a scrollable box.
- An ordered four-step progress list. Extraction and retrieval report real session/claim state; references show an indeterminate pending state. Step 3 stays **Coming in a later phase**.
- A **Results summary** shows counts from the claims, retrieval, evidence, and not-checked data. Filter buttons cover all claims, claims with sources, claims with no sources, and claims not searched; empty filters are disabled.
- A **Claims to check** list shows ten claims per page with previous/next controls, the current page, and the displayed claim range. Search-limit disclosure appears once, not on every capped claim.
- Each claim is a collapsed card with a text status and a claim-specific expand control. Expanding shows the claim, source sentence, optional context, and the manual Google Scholar link. Evidence is grouped in that same card and visibly tied to the claim.
- Each not-checked sentence shows a plain-language reason: question, instruction, opinion, too short, no verb, or other. A detected title or heading is recorded with that reason; the current UI displays its generic “Not a checkable claim” fallback.
- Loading placeholders are shown only while claims or evidence requests are actually pending; they respect reduced-motion settings.
- No claim-outcome wording appears on this screen.

## Behaviour
- Poll `GET /verification/{id}` every two seconds while status is `pending` or `processing`. Stop at `completed`/`failed`, after two minutes, or when the page unmounts.
- On `completed`, fetch `GET /verification/{id}/claims`; show a skeleton while loading and a retryable error state if that request fails.
- When no claims are checkworthy, explain that no checkable factual claims were found and link to `/verify`.
- On `failed`, show only a generic failure message and a link to `/verify`; preserve the delete action and never display backend internals.
- Announce processing-step changes politely. Render all submitted and retrieved text as plain text.

## Acceptance
- Claims remain in API order. Pagination, active filters, and expanded-card state do not reset during polling updates.
- Original text, claim cards, and not-checked sections are keyboard-operable and expose their expanded state.
- A claim and its evidence remain in one card, including the source/context and Google Scholar details.
- No progress or verification outcome is implied for future pipeline stages.
