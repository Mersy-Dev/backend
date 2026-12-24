# Evaluation Metrics

## Claim verification (three classes)
Accuracy, precision, recall, F1 per class, macro-F1, confusion matrix. Treat "wrongly marked Supported" as the most harmful error and report it separately.

## Retrieval
Precision@K, Recall@K (K = 1, 3, 5, 10), MRR, NDCG. Compare keyword-only, embedding-only and combined retrieval.

## Reference validation
Per-outcome precision/recall for Matched, Partially matched, Not located; DOI-check accuracy.

## Abstention
Rate of correct "Insufficient" decisions, rate of wrongly abstaining on answerable claims, coverage vs accuracy curve.

## Calibration (see `calibration.md`)
Expected calibration error, reliability diagram.

## End-to-end
Claim extraction quality (precision/recall of checkworthy claims against manual annotation), processing time per submission.

## Reporting rules
- Only real measured numbers. The sample figures in the original blueprint are hypothetical.
- Report dataset, split, model versions, hardware, seeds.
- Include error analysis with examples.
- Track experiments in MLflow (EV-02).
