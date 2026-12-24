# VerifAI: AI-Powered Academic Information Verification

## Run the backend
    cd backend
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python -m pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
    cp .env.example .env            # set a long random JWT_SECRET
    uvicorn app.main:app --reload   # docs at http://localhost:8000/docs
    pytest                          # backend tests

If port 8000 is stuck on Windows, run `uvicorn app.main:app --reload --port 8001`,
set `BACKEND_URL=http://localhost:8001` in `frontend/.env.local`, then restart
`npm run dev`.

The backend pins spaCy at `3.8.7` and uses `en_core_web_sm` `3.8.0`. Installing the
model requires access to `github.com`. For an offline install, download the pinned
wheel above on a connected machine and install its local path, for example:
`python -m pip install .\en_core_web_sm-3.8.0-py3-none-any.whl`.
PyTorch and Transformers are not needed for Phase 3.

## Trying the extractor

From `backend/`, preview a UTF-8 file or pipe text through stdin:

```powershell
.\.venv\Scripts\python.exe .\scripts\extract_preview.py .\answer.txt
Get-Content .\answer.txt -Raw | .\.venv\Scripts\python.exe .\scripts\extract_preview.py
Get-Content .\answer.txt -Raw | .\.venv\Scripts\python.exe .\scripts\extract_preview.py --claims-only
```

The preview displays every sentence with its checkworthy flag and skip reason by
default (`--all` is also available); `--claims-only` filters skipped sentences.
It ends with counts by skip reason and runs locally without a database or network
access. Extraction quality will be assessed in Phase 8 and with real answers using
this preview script.

## Checking academic API access

From `backend/`, run the manual-only smoke script to make one query each to
Crossref and OpenAlex and print up to three results from each:

```powershell
.\.venv\Scripts\python.exe .\scripts\source_smoke_test.py
```

Choose sources and a query with `--sources` and `--query`; the supported source
names are `crossref`, `openalex`, `semantic_scholar`, and `europe_pmc`:

```powershell
.\.venv\Scripts\python.exe .\scripts\source_smoke_test.py --sources semantic_scholar,europe_pmc --query "Dartmouth artificial intelligence 1956"
```

This script requires network access and is not run by pytest. Set `CONTACT_EMAIL`
only in the private `backend/.env` for the Crossref/OpenAlex polite pools. An
optional `SEMANTIC_SCHOLAR_API_KEY` belongs only in that private file; it is sent
as an `x-api-key` header and is never placed in the URL or logs. Mocked tests
never contact the real APIs.

## Manual retrieval probe

The retrieval probe runs the real claim retrieval pipeline against the claims in
`backend/evaluation/retrieval_gold.json`. It uses external APIs and the configured
`CONTACT_EMAIL`; run it manually from `backend/`, never from pytest:

```powershell
.\.venv\Scripts\python.exe .\scripts\retrieval_probe.py
.\.venv\Scripts\python.exe .\scripts\retrieval_probe.py --top 10 --json .\evaluation\retrieval_probe.json
.\.venv\Scripts\python.exe .\scripts\retrieval_probe.py --diagnose --parallel-claims
```

It prints the claim-derived queries, result counts, elapsed time, distinct
OpenAlex/Crossref work types, ranked candidates, and ranks of any labelled DOI.
Diagnostic mode reports source/query DOI stages and per-stage timing without
printing claim or query text; `--parallel-claims` warms embeddings and diagnoses
up to three claims concurrently. This five-claim probe is small and partly
unlabelled; it is a tuning aid, not an accuracy result.

External retrieval is opt-in per submission (`search_external_sources`, default
`false`). Only queries derived from that claim are sent to academic sources; the
full submission and account/session identifiers are not sent. If a returned
source lacks an abstract, its validated DOI may also be sent to OpenAlex for a
batched lookup; this is described in the frontend privacy notice. Retrieval is
protected by a process-wide source-request limit and a per-user limit of 10
opt-in submissions per 24 hours; the latter resets when the backend process
restarts.

## Manual retrieval labelling

The gold set can be grown manually with:

```powershell
cd backend
.\.venv\Scripts\python.exe .\scripts\label_helper.py
.\.venv\Scripts\python.exe .\scripts\label_helper.py --claim "The exact claim"
```

This script uses the live retrieval system and prints only candidates returned
by VerifAI. Enter numbered candidates, `none` for no relevant candidate, or a
blank line to skip. The default writes `backend/evaluation/retrieval_gold.labelled.json`;
`--write` overwrites `retrieval_gold.json`. Do not infer recall from this helper:
it can label only candidates the system found. DOIs discovered by hand through
the manual Google Scholar link should be added too.

## Resetting the development evidence table

The new evidence metadata columns require a one-time development-only reset
because Alembic migrations are not implemented yet. From `backend/`, run:

```powershell
.\.venv\Scripts\python.exe -m scripts.reset_evidence_table
```

The script refuses to run if `evidence_sources` contains any rows. It must never
be used after real data exists; deployment schema changes require Alembic
migrations instead.

## Offline embedding model and smoke test

The embedding wrapper uses the pinned
`sentence-transformers/all-MiniLM-L6-v2` revision. To prepare a local copy on a
machine with network access, save that fixed revision to a model folder:

```powershell
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', revision='1110a243fdf4706b3f48f1d95db1a4f5529b4d41', trust_remote_code=False).save(r'C:\models\all-MiniLM-L6-v2')"
```

Copy the folder to the offline machine and set `EMBEDDING_MODEL_PATH` in the
private `backend/.env`, for example `EMBEDDING_MODEL_PATH=C:\models\all-MiniLM-L6-v2`.
When this setting is empty, the model downloads lazily on first embedding use.
`EMBEDDING_BATCH_SIZE` defaults to 32.

The real-model similarity smoke test is optional and is excluded from normal
tests. From `backend/`, run:

```powershell
$env:RUN_MODEL_TESTS = "1"
pytest -m model
Remove-Item Env:RUN_MODEL_TESTS
```

On shells that support inline environment assignments, the equivalent is
`RUN_MODEL_TESTS=1 pytest -m model`. This one test downloads or loads the model;
its similarity comparison is a smoke check, not an evaluation result.

## Status
- Phases 1 and 2 foundations are complete.
- Phase 3 backend (spaCy extraction, claim persistence, background processing,
  failure recovery, and claims endpoint) and the P3-09 frontend claim screen are implemented.
- Phase 4 retrieval and the frontend opt-in privacy notice/progress UI are
  implemented. The manual retrieval probe is for tuning only; formal
  known-claim Precision@5 evaluation remains in Phase 8.
