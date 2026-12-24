# Phase 8: Evaluation and Security Testing

**Goal:** Measure whether the system actually works, and demonstrate that its security measures hold.

```powershell
pip install scikit-learn pandas matplotlib seaborn datasets evaluate mlflow
```

## Tasks
- P8-01 Build the evaluation dataset (see `evaluation/datasets.md`): SciFact subset plus a custom labelled set of student-relevant claims. Split by source document.
- P8-02 Claim verification metrics (`evaluation/metrics.md`): accuracy, precision, recall, per-class and macro-F1, confusion matrix.
- P8-03 Retrieval metrics: Precision@K, Recall@K, MRR, NDCG.
- P8-04 Calibration study (`evaluation/calibration.md`): decide whether numeric confidence can be shown.
- P8-05 Abstention evaluation: how often the system correctly says "Insufficient evidence", and how often it wrongly does.
- P8-06 Usability study (`evaluation/usability-study.md`): SUS, task completion, time, feedback.
- P8-07 Security test suite (`security/security-testing.md`).
- P8-08 Write up results, error analysis and limitations. Report real numbers only.

## Acceptance criteria
- Every metric in `evaluation/metrics.md` has a computed value and a reproducible script/notebook in `backend/evaluation/`.
- Security tests are automated where possible and results are tabulated.
- Limitations section lists failure modes honestly.
