# Datasets

| Dataset | Use | Notes |
| --- | --- | --- |
| SciFact | Primary: scientific claims against research abstracts | Closest to academic verification |
| FEVER | Fact verification against Wikipedia | General claims |
| VitaminC | Contrastive fact verification | Tests sensitivity to small changes |
| MNLI | NLI pretraining reference | Used by candidate models |
| Public publications | Retrieval and reference-validation tests | From Crossref/OpenAlex |
| Custom set | Claims typical of Nigerian university student AI answers | Small, carefully labelled |

## Custom dataset (P8-01)
- Collect AI-generated academic answers across several subjects.
- Extract claims; label each Supported / Contradicted / Insufficient with evidence references; record annotator and notes.
- Include fabricated and partially wrong references for reference validation.
- Two annotators on a subset to measure agreement (Cohen's kappa).

## Phase 4 passage development set
- `backend/evaluation/passage_judgements.json` is the first passage-level development set for Phase 5 NLI.
- The premise is the judged passage and the hypothesis is the associated claim.
- Labels distinguish supports, contradicts, related but not claim-stating, and unrelated passages.
- Only passages retrieved by our own system can be entered this way, so recall is overestimated and these judgements must not be reported as accuracy results.

## Splits
Train / validation / test, split by **source document** to prevent leakage. Fix random seeds; keep split files in `backend/evaluation/data/`.

## Licensing
Record each dataset's licence and citation. Do not commit large raw datasets; store download scripts instead (EV-01).

The official SciFact release is used for the Phase 5 manual candidate
evaluation. Its claim and evidence-annotation JSONL files are licensed
CC BY 4.0; corpus abstracts are ODC-By 1.0 through S2ORC. The release and
downloaded data are stored only under `backend/evaluation/data/`, which is
git-ignored and is never read by normal pytest.
