# Screen 7: Academic Reference Verification

**Route:** `/results/[id]`, as a section on the results page  
**Task:** P6-09 (complete)

## Submission and disclosure

- Reference checking has its own unchecked opt-in on `/verify`; it is independent
  of evidence search. The result URL uses the non-secret `refs=1` UI hint when
  selected.
- The adjacent plain-language notice and the `/profile` privacy section state
  that each of up to 30 citations sends only its validated DOI or parsed title,
  author surnames, year, and venue to Crossref and OpenAlex. They explain the
  daily limit of 10 reference-checked submissions, possible third-party logs,
  that full text/name/email are not sent, and that opting out still allows
  local citation detection without external requests.
- Deleting a submission or account removes stored reference results from
  VerifAI, not copies retained by third-party services.

## Results section

- The heading is **References found in your text**. The summary uses the API
  counts for matched, partly matched, not located, and not checked.
- Empty, not-requested, loading, and retryable request-error states are shown.
- If the API returns no reference-list entries, the page uses the claim-level
  `claim_citations` values to count available in-text citation markers. It says
  “N in-text citations were found, but no reference list was found, so they
  could not be checked.” when any are present; otherwise it says “No reference
  list was found in your text.”
- Reference retrieval is polled independently from claim and evidence work
  every two seconds. It stops when checking is done or failed, when local
  extraction is finished and checking was not requested, or at the existing
  two-minute/four-minute page cap.
- Step 4 is a real step: `Checking references...`, `Done`,
  `The reference check could not be completed`, or
  `Skipped: reference checking was not requested`. No numeric progress is
  implied.
- One neutral note explains that a mismatch is a prompt for the student to
  inspect the source, not a misconduct finding.

## ReferenceCard

- Shows the submitted citation as plain text under **Reference as written** and
  a text-labelled status:
  - **Matches a published record**
  - **Similar publication found; some details differ**
  - **Not located in the databases searched**
  - **Not checked**
- A collapsible **Details** table compares Title, Authors, Year, Venue, and DOI
  using **As cited**, **Found record**, and a text result. Similarity values are
  never shown. A one-year difference explains that online and print years may
  differ.
- A not-located result always says:
  “This does not prove the reference is fabricated: the databases searched do
  not cover every publication.”
- A found record is shown only for matched or partial entries. For
  `doi_points_to_different_work`, the card instead identifies the cited DOI's
  different publication by title and year.
- DOI links require a valid DOI shape. Record links accept only HTTP or HTTPS;
  other URL values remain plain text. External links open with
  `rel="noopener noreferrer"`.
- Retraction, different-work DOI, and too-little-detail flags are presented as
  text. Submitted and retrieved strings remain plain text, and long values wrap
  on narrow screens.

## Acceptance

- The three reference outcomes and not-checked state are text-labelled.
- Field differences, no-proof wording, DOI mismatch, flags, empty/loading/error
  states, and safe links are covered by Vitest.
- Claim/evidence display remains independent of reference status and results.
