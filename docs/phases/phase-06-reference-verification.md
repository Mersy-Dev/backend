# Phase 6: Academic Reference Verification

**Goal:** Detect citations in submitted text and check whether each corresponds to a real publication with matching details.

## Tasks

### P6-01 `AcademicReference` model (backend done)
`academic_references`: `id`, `session_id` (FK), `raw_text`, `parsed_authors` (JSON), `parsed_title`, `parsed_venue`, `parsed_year`, `parsed_doi`, `match_status` (`matched` | `partial` | `not_located`), `matched_record` (JSON), `field_checks` (JSON per field), `notes`.

### P6-02 Citation extraction (backend done)
Detect reference lists and in-text citations (APA, Harvard, numbered lists, bare DOIs). Handle messy AI-generated formatting.

### P6-03 Citation parsing (backend done)
Extract authors, title, venue, year, DOI. Use regex for DOIs and years; use a parsing library or model for the rest. Keep `raw_text` always.

### P6-04 DOI lookup (backend done)
If a DOI is present, resolve through Crossref. Record whether it exists and whether the returned title/authors/year match the citation. A DOI that exists but points to a different work is a key warning signal.

### P6-05 Bibliographic search and fuzzy matching (backend done)
No DOI: search Crossref and OpenAlex by title and authors. Fuzzy-match titles (normalised, token-based), compare author surnames, year, venue.

### P6-06 Match classification (backend done)
- `matched`: title, first-author surname, exact year and DOI (when cited) agree. Venue is compared and reported, but venue differences alone do not downgrade a match.
- `partial`: a similar publication exists but some field differs (record which).
- `not_located`: nothing credible found. UI must state this does not prove the reference is fabricated.

### P6-07 References endpoint (backend done)
`GET /api/verification/{id}/references` (ownership enforced).

### P6-08 Tests (backend done)
Fixtures: a real citation, a citation with wrong year, a citation with wrong author, a fabricated-looking citation, a DOI pointing to a different paper. Mock HTTP.

Regression coverage also exercises title/subtitle and Unicode normalization,
initials and `et al.`, `&`/`and`, venue-only differences, best-candidate
selection, retraction and DOI flags, numbered links, citations without a list
entry, bare DOI parsing, messy formatting, caps/order, lookup failure
isolation, opt-in/quota/ownership, and reference/citation deletion cascades.

### [x] P6-09 Frontend: reference validation
An independent, default-off reference-check opt-in with an adjacent third-party
privacy notice is implemented on `/verify`; `/profile` repeats the data-use,
quota, logging, and deletion facts. Both opt-ins can be selected together and
are represented by non-secret results-page hints.

The results page loads and independently polls the references endpoint,
continues to show claim/evidence state without waiting for reference checks,
and gives reference step statuses from the backend without numeric progress.
The References section shows API counts and source-order cards, including
loading, retry, empty, and not-requested states. `ReferenceCard` provides
plain-text citation display, text-labelled outcomes, field-by-field details,
the required not-located disclaimer, safe DOI/HTTP(S) links, and textual
warnings.
When the references response is empty, the results page uses claim-level
`claim_citations` markers to distinguish citations without a reference-list
entry from text with no reference list.

See [`../screens/07-reference-verification.md`](../screens/07-reference-verification.md)
for the implemented screen behavior and wording.

## Acceptance criteria
- Each of the three outcomes is reachable in tests.
- [x] Field-level differences are shown to the student.
- [x] Reference loading and polling run independently of claim/evidence display.
- [x] Submitted and retrieved reference text is rendered as plain text.

The constructed 24-entry probe is an informal diagnostic set, not an accuracy
result. Its inputs and live outcomes are saved under
`backend/evaluation/reference_gold.json` and
`backend/evaluation/reference_probe_output.txt`. Thresholds remain DRAFT until
Phase 8 evaluation.
