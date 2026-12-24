# Security Testing Plan (Phase 8, P8-07)

Automate with pytest where possible; record results in a table for the write-up.

| ID | Test | Expected |
| --- | --- | --- |
| ST-01 | Access another user's session, claims, results, references, report | 404 |
| ST-02 | Call protected endpoints without or with a forged/expired token | 401 |
| ST-03 | Login brute force | 429 after limit |
| ST-04 | Register/login with unknown vs wrong credentials | Identical responses |
| ST-05 | Submit oversized text | 422 |
| ST-06 | Submit control characters and unusual Unicode | Sanitised, no crash |
| ST-07 | Prompt-injection text in submission | Verdicts unaffected |
| ST-08 | Prompt-injection text inside mocked evidence passage | Verdicts governed by NLI/aggregation only |
| ST-09 | Model output with unexpected label | Converted to `insufficient` |
| ST-10 | SQL-injection-style strings in text, title, subject, search params | Treated as data |
| ST-11 | Script/HTML in text and title | Stored as text, displayed as text |
| ST-12 | Account deletion | All related data removed |
| ST-13 | Response headers present | nosniff, DENY, no-referrer |
| ST-14 | CORS from a disallowed origin | Rejected |
| ST-15 | Upload abuse (deferred): wrong type, oversized, EICAR, path traversal names | Rejected/quarantined |
| ST-16 | Secrets scan of repository | No keys or `.env` committed |
| ST-17 | Dependency audit (`pip-audit`, `npm audit`) | No unresolved high issues |

## Frontend automated tests

These tests use mocked backend responses and cover frontend or Next.js boundary behavior only; they do not replace backend security tests.

- **ST-02 (partial):** verifies frontend 401 mapping, cookie clearing when the mocked backend returns 401, and cookie-presence route redirects. It does not verify backend JWT validation or ownership checks.
- **ST-11 (rendering only):** verifies submitted `<script>` markup is rendered as text with no script element in the results page. It does not test backend storage.

No other ST items are claimed as covered by the frontend suite.
