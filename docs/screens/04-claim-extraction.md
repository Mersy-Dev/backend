# Screen 4: Claim Extraction and Processing
**Route:** `/results/[id]` **Task:** P3-09

## Contents
- The submitted text, displayed as plain text, plus the session status.
- An ordered four-step progress list. Step 1, **Extracting claims**, is the only real step in Phase 3. Steps 2–4 (retrieving evidence, verifying claims, checking references) say **Coming in a later phase** and are never shown as running or complete.
- After extraction completes, a summary (`N claims found to check, M sentences not checked.`), a **Claims to check** list, and a collapsed **Not checked** section.
- Each checkworthy claim has a neutral **Extracted** label, its claim text, and keyboard-operable collapsed controls for **Source sentence** and optional **Context**.
- Each not-checked sentence shows a plain-language reason: question, instruction, opinion, too short, no verb, or other.
- A neutral note explains that academic-source verification arrives in a later phase. No verification verdicts appear on this screen.

## Behaviour
- Poll `GET /verification/{id}` every two seconds while status is `pending` or `processing`. Stop at `completed`/`failed`, after two minutes, or when the page unmounts.
- On `completed`, fetch `GET /verification/{id}/claims`; show a loading state and a retryable error state if that request fails.
- When no claims are checkworthy, explain that no checkable factual claims were found and link to `/verify`.
- On `failed`, show only a generic failure message and a link to `/verify`; preserve the delete action and never display backend internals.
- Announce status updates politely. Render all submitted and retrieved text as plain text.

## Acceptance
- Extracted claims remain in API order and are visually distinct from not-checked sentences.
- Source/context and not-checked sections are operable by keyboard and expose `aria-expanded`.
- No progress or verification outcome is implied for future pipeline stages.
