# Confidence Calibration (P8-04)

A model's score is not the probability that a claim is true. Numeric confidence is hidden in the UI until it passes this study.

## Procedure
1. Run the pipeline on the held-out test set; record predicted label and score.
2. Bin predictions by score; compare average score to observed accuracy per bin.
3. Compute expected calibration error; draw a reliability diagram.
4. If poorly calibrated, apply temperature scaling or isotonic regression fitted on the validation set only; re-evaluate on test.
5. If still unreliable, show qualitative bands (for example "strong / moderate / weak evidence") instead of percentages.

## Decision record
Write the outcome in `DECISIONS.md` (D-09 follow-up).
