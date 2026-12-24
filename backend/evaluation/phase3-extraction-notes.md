# Phase 3 Extraction Notes

These are informal observations from manual trials, not accuracy results.

1. First-person statements of intent were initially kept as checkworthy claims; the extractor now skips sentences whose grammatical root subject is first person.
2. Abstract claims without named entities or numbers are kept as checkworthy when they have factual verbs, but may later receive an Insufficient evidence outcome in Phase 5.
3. A causal relative clause such as `..., which contributes to disparities in access ...` stays inside one claim and is not split. This is a known limitation and is not fixed here.
4. Sentences with "however" can depend on the previous sentence, which is why `context_sentence` is retained.
5. The splitter attributed a verb in an embedded clause to the main subject and produced a false claim. The conservative splitter now keeps that sentence whole.
6. Sentences with relative clauses can contain two facts in one claim. This remains a known limitation.
7. In-text citations occur within extracted claims; P3-10 will capture them for Phase 4 search and Phase 6 reference checking.
8. Known limitation: participial/ambiguous coordination is not split; precision over recall.

## Next step

Test on real AI-generated answers with references using `backend/scripts/extract_preview.py`.
