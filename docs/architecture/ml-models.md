# Machine Learning Models

| Purpose | Model | Phase | Notes |
| --- | --- | --- | --- |
| Sentence segmentation, NER, parsing | spaCy `en_core_web_sm` | 3 | Fast, CPU |
| Claim classification (optional) | Pretrained transformer (BERT/DeBERTa) | 3 | Only if rules are insufficient |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` | 4 | Fixed revision below; CPU inference; compare alternatives in Phase 8 |
| Re-ranking (optional) | Cross-encoder | 4 | If retrieval precision is low |
| NLI | `facebook/bart-large-mnli` or DeBERTa-MNLI | 5 | ~1.6 GB for BART-large; use smaller fallback on weak hardware |

## Principles
- Pretrained first. Fine-tune only if Phase 8 shows a meaningful gap (EV-03).
- Load once, reuse. Record `model_name` and `model_version` with every result.
- Semantic similarity finds relevance, not truth. NLI judges text relations, not source reliability.
- Models are wrapped behind small interfaces so they can be swapped and mocked in tests.
- Pin versions in `requirements.txt`. Document hardware used for evaluation.

## Phase 4 embedding model
- Model: `sentence-transformers/all-MiniLM-L6-v2`
- Hugging Face revision: `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, resolved from the [Hugging Face model API](https://huggingface.co/api/models/sentence-transformers/all-MiniLM-L6-v2).
- Load lazily and once under a thread-safe singleton; always pass the fixed model name and revision, `trust_remote_code=False`, and CPU device.
- `EMBEDDING_MODEL_PATH` may point to a pre-downloaded local model folder for offline use. `EMBEDDING_BATCH_SIZE` defaults to 32. The wrapper sanitizes control characters, relies on the model tokenizer's `max_seq_length` truncation, and returns L2-normalized NumPy `float32` rows.
- Keep vectors in memory only, per D-11. The database has no embedding column and no vector store is used.

### Draft passage-ranking heuristic
`relevance = clip(0.7 * cosine_similarity + 0.3 * lexical_score, 0, 1)`, where lexical score is the share of unique claim content lemmas found in a passage (stopwords excluded; numbers and years included). Halve title-only relevance and attach the `title_only` flag. The default minimum relevance is `0.30`. These weights and threshold are draft ranking aids, not validated measures; tune and evaluate them in Phase 8.
