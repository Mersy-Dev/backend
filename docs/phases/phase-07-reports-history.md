# Phase 7: Reports, History and Dashboard Statistics

**Goal:** A downloadable/printable final report, searchable history, and real dashboard numbers.

## Tasks
- P7-01 `Report` model: `id`, `session_id`, `generated_at`, `format`, `content` or `file_path`.
- P7-02 `services/report_generator.py`: assemble session details, original text, claim count, per-claim results with evidence, reference results, sources list, "needs further investigation" list.
- P7-03 `GET /api/verification/{id}/report` (and `?format=pdf|html`). Ownership enforced. Decide format in Q-06.
- P7-04 History search and filter: query params `q`, `subject`, `status`, `from`, `to`, pagination.
- P7-05 Session comparison: select two sessions and compare claim outcomes.
- P7-06 Dashboard statistics endpoint: total sessions, supported, contradicted, insufficient counts, recent activity.
- P7-07 Frontend: report view, download and print stylesheet (`screens/09-final-report.md`), history filters, dashboard cards.
- P7-08 Tests: report contains required sections; another user cannot download a report; statistics are correct.

## Acceptance criteria
- A completed session produces a report with all eight required sections from the blueprint.
- Printing the report page is clean (no navigation chrome).
- Dashboard numbers match database counts.
