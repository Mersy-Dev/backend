# Security Requirements

Security is a dedicated component of the project (design, implementation, testing).

## Implemented (Phase 1)
Argon2 hashing; JWT auth; ownership enforcement (404); uniform login errors with timing equalisation; generic registration conflict message; input length validation and control-character stripping; CORS allow-list; security headers; rate limits; account deletion cascade.

## Required, by area
| Area | Requirement | Task |
| --- | --- | --- |
| Accounts | Change password, update profile, require current password | SEC-01 |
| Sessions | Token expiry, optional refresh/logout strategy, JWT in an httpOnly cookie managed by Next.js route handlers | D-10 |
| Proxy rate limiting | Trust `X-Forwarded-For` only from the Next.js proxy so limits are per client IP | SEC-07 (before deployment) |
| Access control | Every query filtered by owner; `require_role` for any admin function | ongoing |
| API keys | Environment variables only; never in repo, logs, exception text or responses | ongoing |
| External APIs | Use fixed HTTPS base URLs and query parameters; validate DOI values before lookup; limit bodies to 2 MB; apply source-specific bounded timeouts and retries; read polite-pool contact email only from private environment configuration; keep API keys only in private environment configuration; send Semantic Scholar's key in its required `x-api-key` header and OpenAlex's key in its required `api_key` parameter; never log request URLs, keys, response bodies, contact details, or submitted text | P4-02, P4-03, P4-04, P4-05, P4-12 |
| Embedding model | Load only the fixed, pinned model name/revision; explicitly disable remote code; allow a local `EMBEDDING_MODEL_PATH` for offline use; never derive model identifiers or paths from submitted/retrieved text | P4-08 |
| Third-party disclosure | External search is opt-in per submission and disabled by default. Short claim-derived phrases are sent to Crossref, OpenAlex, Semantic Scholar or Europe PMC; when enabled, the full claim sentence is also sent to OpenAlex semantic search. For returned records that lack abstracts, validated DOI identifiers may also be sent to OpenAlex for a batched abstract lookup. `/verify` explains the disclosure before opt-in; `/profile` repeats the facts and states that VerifAI deletion cannot remove third-party service logs. | D-12, D-14, P4-15 |
| Reference third-party disclosure | Reference checks have a separate unchecked opt-in. For up to 30 references per submission, only a validated DOI or the parsed title, author surnames, year and venue of each citation are sent to Crossref/OpenAlex; never the full submission, account name or email. The notice on `/verify` explains the 10-submission daily limit, third-party logging, and the opt-out behavior; `/profile` repeats those facts and explains deletion limits. Reference text is untrusted data and citation URL strings are never fetched. | P6-04 to P6-09 |
| Retrieval resource limits | Limit all outgoing source requests to 60/minute process-wide (wait rather than fail), concurrent retrieval sessions to two, and opt-in submissions to 10/user/24h in process memory; safely report failures without source exception text or URLs. The user quota resets on restart. | P4-13 |
| Prompt injection | See `prompt-injection.md` | P3, P5 |
| Uploads | See `file-upload-security.md` | SEC-04 |
| Audit | Log logins, failures, deletions, report downloads | SEC-02 |
| Privacy | Retention policy, deletion tooling, user-visible explanation | SEC-06 |
| Transport | HTTPS in production; HSTS | SEC-05 |
| Database | Alembic revision gating and reviewed migrations; least-privilege DB user in production | SEC-03 (implemented), SEC-05 |
| Dependencies | Pin versions; run `pip-audit` and `npm audit` regularly | ongoing |
| Secrets | `.env` never committed; strong `JWT_SECRET` | ongoing |

## Coding rules
- No string-built SQL.
- Never log passwords, tokens, or full submitted text.
- Never return password hashes or internal errors.
- Frontend renders untrusted text as plain text only.
- Add a test for every security control.
