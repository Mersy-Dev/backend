from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Callable

import numpy as np
from spacy.tokens import Doc

from ..ml.embedding_model import EmbeddingUnavailableError, embed
from .claim_extraction import _load_nlp
from .passages import Passage

_EMBEDDING_WEIGHT = 0.7
_LEXICAL_WEIGHT = 0.3
_MAX_TEXT_LENGTH = 1_000_000
EmbedFunction = Callable[[list[str]], np.ndarray]


@dataclass(frozen=True)
class RankedPassage:
    passage: Passage
    relevance: float
    embedding_score: float
    lexical_score: float
    flags: list[str]


def _sanitize_text(text: str) -> str:
    decoded = text.encode("utf-8", errors="replace").decode("utf-8")
    cleaned = "".join(
        " " if unicodedata.category(character) == "Cc" else character
        for character in decoded
    )
    return re.sub(r"\s+", " ", cleaned).strip()[:_MAX_TEXT_LENGTH]


def _content_lemmas(doc: Doc) -> set[str]:
    words: set[str] = set()
    for token in doc:
        if token.is_punct or token.is_space:
            continue
        if token.like_num:
            words.add(token.text.casefold())
        elif token.is_alpha and not token.is_stop:
            words.add((token.lemma_ or token.text).casefold())
    return words


def _lexical_score(claim_lemmas: set[str], passage: Doc) -> float:
    if not claim_lemmas:
        return 0.0
    passage_lemmas = _content_lemmas(passage)
    return len(claim_lemmas.intersection(passage_lemmas)) / len(claim_lemmas)


def _normalized_text(text: str) -> str:
    text = re.sub(r"[^\w\s]", " ", text.casefold(), flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _is_near_duplicate(first: str, second: str) -> bool:
    first_normalized = _normalized_text(first)
    second_normalized = _normalized_text(second)
    if not first_normalized or not second_normalized:
        return False
    if first_normalized == second_normalized:
        return True
    return (
        f" {first_normalized} " in f" {second_normalized} "
        or f" {second_normalized} " in f" {first_normalized} "
    )


def rank_passages(
    claim_text: str,
    passages: list[Passage],
    embed_fn: EmbedFunction | None = None,
    top_k: int = 5,
    min_relevance: float = 0.30,
) -> list[RankedPassage]:
    """Rank evidence; lexical share is unique claim lemmas found / unique claim lemmas."""
    if type(top_k) is not int or top_k < 0:
        raise ValueError("top_k must be a non-negative integer")
    if (
        isinstance(min_relevance, bool)
        or not isinstance(min_relevance, (int, float))
        or not math.isfinite(min_relevance)
        or not 0.0 <= min_relevance <= 1.0
    ):
        raise ValueError("min_relevance must be between 0 and 1")
    clean_claim = _sanitize_text(claim_text)
    if not clean_claim or not passages or top_k == 0:
        return []

    clean_passage_texts = [_sanitize_text(passage.text) for passage in passages]
    vectors_fn = embed if embed_fn is None else embed_fn
    vectors = np.asarray(
        vectors_fn([clean_claim, *clean_passage_texts]), dtype=np.float32
    )
    if vectors.ndim != 2 or vectors.shape[0] != len(passages) + 1:
        raise ValueError("embed_fn must return one vector per input text")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    normalized_vectors = np.zeros_like(vectors)
    np.divide(vectors, norms, out=normalized_vectors, where=norms > 0)
    embedding_scores = normalized_vectors[1:] @ normalized_vectors[0]

    docs = list(_load_nlp().pipe([clean_claim, *clean_passage_texts]))
    claim_lemmas = _content_lemmas(docs[0])

    candidates: list[tuple[int, RankedPassage]] = []
    for index, (passage, passage_doc) in enumerate(
        zip(passages, docs[1:], strict=True)
    ):
        embedding_score = float(embedding_scores[index])
        lexical_score = _lexical_score(claim_lemmas, passage_doc)
        relevance = float(
            np.clip(
                _EMBEDDING_WEIGHT * embedding_score
                + _LEXICAL_WEIGHT * lexical_score,
                0.0,
                1.0,
            )
        )
        flags: list[str] = []
        if passage.title_only:
            relevance *= 0.5
            flags.append("title_only")
        if relevance >= min_relevance:
            candidates.append(
                (
                    index,
                    RankedPassage(
                        passage=passage,
                        relevance=relevance,
                        embedding_score=embedding_score,
                        lexical_score=lexical_score,
                        flags=flags,
                    ),
                )
            )

    candidates.sort(key=lambda item: (-item[1].relevance, item[0]))
    selected: list[RankedPassage] = []
    for _index, candidate in candidates:
        if any(
            _is_near_duplicate(candidate.passage.text, kept.passage.text)
            for kept in selected
        ):
            continue
        selected.append(candidate)
        if len(selected) == top_k:
            break
    return selected
