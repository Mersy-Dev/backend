# API Reference

Base path `/api`. JSON. `Authorization: Bearer <token>` for authenticated routes. Rate limits per IP.

## Implemented
| Method | Path | Auth | Request | Response | Limit |
| --- | --- | --- | --- | --- | --- |
| POST | `/auth/register` | no | `{email, full_name, password}` | `UserOut` 201 | 5/min |
| POST | `/auth/login` | no | `{email, password}` | `{access_token, token_type}` | 10/min |
| GET | `/auth/me` | yes | none | `UserOut` | 120/min |
| DELETE | `/auth/me` | yes | none | 204 | 120/min |
| POST | `/verification/submit` | yes | `{text, title?, subject?, search_external_sources?, check_references?}` (`false` by default) | `SessionOut` 201; reference and evidence opt-ins each have separate 10-submissions-per-user-per-24-hours quotas | 20/hour |
| GET | `/verification/history` | yes | none | `SessionOut[]` | 120/min |
| GET | `/verification/{id}` | yes | none | `SessionDetailOut` | 120/min |
| GET | `/verification/{id}/claims` | yes | none | ordered `ClaimOut[]`, including non-checkworthy claims | 120/min |
| GET | `/verification/{id}/evidence` | yes | none | ordered `[{claim_id, claim_status, evidence: EvidenceSourceOut[]}]` | 120/min |
| GET | `/verification/{id}/references` | yes | none | `{references_status, counts, references: AcademicReferenceOut[]}` | 120/min |
| DELETE | `/verification/{id}` | yes | none | 204 | 120/min |
| GET | `/health` | no | none | `{status}` | 120/min |

## Planned
| Method | Path | Phase |
| --- | --- | --- |
| GET | `/verification/{id}/results` | 5 |
| GET | `/verification/{id}/report` | 7 |
| GET | `/verification/history?q=&subject=&status=&from=&to=&page=` | 7 |
| GET | `/dashboard/stats` | 7 |
| PATCH | `/auth/me` | SEC-01 |
| POST | `/auth/change-password` | SEC-01 |

## Status codes
200/201/204 success; 401 unauthenticated; 404 not found or not owned; 409 conflict; 422 validation; 429 rate limited. Never return stack traces.

## Statuses
Session: `pending`, `processing`, `completed`, `failed`. Claim processing status: `extracted`, `retrieving`, `retrieved`, `no_evidence`, `failed`. Claim verdicts (Phase 5): `supported`, `contradicted`, `insufficient`. Reference: `matched`, `partial`, `not_located`.

External retrieval is opt-in per submission and disabled by default. The
frontend presents the third-party query notice on `/verify` and repeats the
privacy and deletion details on `/profile`. Claim statuses are `extracted`,
`retrieving`, `retrieved`, `no_evidence`, and `failed`.
