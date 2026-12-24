# Phase 5: AI-Powered Claim Verification (NLI)

**Goal:** Decide, per claim, whether the retrieved evidence supports it, contradicts it, or is insufficient, and explain why.

## Tasks

### P5-01 NLI model wrapper
`ml/nli_model.py`: load `facebook/bart-large-mnli` (or DeBERTa-MNLI, Q-04) once. `predict(premise, hypothesis) -> {entailment, contradiction, neutral}` probabilities. Premise = evidence passage, hypothesis = claim. Batch support; CPU fallback; truncate long passages safely.
**Status: complete** — lazy pinned wrapper and fake-model unit tests are implemented. No claim-verification pipeline integration is part of this slice.

### P5-02 `VerificationResult` model
`verification_results`: `id`, `claim_id` (FK, unique), `label` (`supported` | `contradicted` | `insufficient`), `nli_scores` (JSON), `explanation`, `calibrated_confidence` (nullable), `model_name`, `model_version`, `created_at`. Add `ResultOut` schema.

### P5-03 Claim-evidence scoring
Run NLI on each (claim, top-K passage) pair. Keep per-passage output linked to its `EvidenceSource`.

### P5-04 Aggregation
`services/claim_verification.py`: combine passage-level outputs weighted by relevance and source credibility. Handle conflicting sources explicitly (some entail, some contradict) by lowering certainty and showing both.

### P5-05 Abstention rules
Return `insufficient` when: no relevant passages, relevance below threshold, NLI mostly neutral, sources conflict without a clear weight, or only low-credibility sources. Thresholds live in config and are tuned in Phase 8.

### P5-06 Explanation generation
Plain-language template explanation referencing the specific passage and source ("Supported by [source], which states..."). Quotes from sources must be short and clearly attributed. No fabricated claims in explanations.

### P5-07 Output validation
Final label must be one of the three allowed values; anything else becomes `insufficient` and is logged. If an LLM is ever used for explanations, its output is validated and never trusted as an instruction (see `security/prompt-injection.md`).

### P5-08 Results endpoint
`GET /api/verification/{id}/results` returns claims with result and evidence list (ownership enforced).

### P5-09 Tests
Unit tests with fixed premise/hypothesis pairs (the Dartmouth 1956 vs 1965 examples). Test aggregation and abstention logic with synthetic scores. Mock the model in API tests to keep them fast.

### P5-10 Frontend: results and evidence
Claim cards with status badges, evidence examination view (`screens/06-claim-results.md`, `screens/08-evidence-examination.md`).

## Acceptance criteria
- 1956 claim returns Supported; 1965 claim returns Contradicted; an unsupported superlative returns Insufficient.
- Numeric confidence is hidden until calibration (P8-04) is complete.
- Every result stores model name and version.
