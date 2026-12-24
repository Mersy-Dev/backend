from __future__ import annotations

import logging
import math
import re
import time
import unicodedata
from dataclasses import dataclass
from typing import Callable, Mapping

import numpy as np
from spacy.tokens import Doc

from ..ml.embedding_model import EmbeddingUnavailableError, embed
from .evidence_dedupe import work_identity
from .claim_extraction import _load_nlp
from .passages import Passage
from .sources.base import SourceRecord

_EMBEDDING_WEIGHT = 0.7
_LEXICAL_WEIGHT = 0.3
_MAX_TEXT_LENGTH = 1_000_000
logger = logging.getLogger(__name__)
EmbedFunction = Callable[[list[str]], np.ndarray]


@dataclass(frozen=True)
class RankedPassage:
    passage: Passage
    relevance: float
    embedding_score: float
    lexical_score: float
    flags: list[str]
    raw_relevance: float | None = None


@dataclass(frozen=True)
class PassageRankDiagnostic:
    passage: Passage
    relevance: float
    embedding_score: float
    lexical_score: float
    rank: int | None
    disposition: str
    raw_relevance: float | None = None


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


def lexical_overlap_scores(claim_text: str, texts: list[str]) -> list[float]:
    clean_claim = _sanitize_text(claim_text)
    clean_texts = [_sanitize_text(text) for text in texts]
    docs = list(_load_nlp().pipe([clean_claim, *clean_texts]))
    claim_lemmas = _content_lemmas(docs[0])
    return [_lexical_score(claim_lemmas, doc) for doc in docs[1:]]


def prefilter_passages(
    claim_text: str,
    passages: list[Passage],
    record_by_reference: Mapping[tuple[str, str], SourceRecord],
    *,
    maximum: int,
    high_title_match: float = 0.5,
    always_keep_works: set[tuple[str, str, int | str]] | None = None,
) -> list[Passage]:
    if type(maximum) is not int or maximum < 1:
        raise ValueError("maximum must be a positive integer")
    if not passages:
        return []

    title_text_by_work: dict[tuple[str, str, int | str], str] = {}
    work_by_reference: dict[tuple[str, str], tuple[str, str, int | str]] = {}
    for reference, record in record_by_reference.items():
        key = work_identity(record)
        work_by_reference[reference] = key
        title_text_by_work.setdefault(key, record.title)

    passage_scores = lexical_overlap_scores(
        claim_text,
        [passage.text for passage in passages],
    )
    work_keys = [
        work_by_reference.get(
            (passage.source_ref.source_api, passage.source_ref.external_id)
        )
        for passage in passages
    ]
    distinct_work_keys = list(dict.fromkeys(key for key in work_keys if key is not None))
    title_scores = lexical_overlap_scores(
        claim_text,
        [title_text_by_work[key] for key in distinct_work_keys],
    )
    high_match_works = {
        key
        for key, score in zip(distinct_work_keys, title_scores, strict=True)
        if score >= high_title_match
    }
    retained_work_keys = high_match_works | (always_keep_works or set())

    highest_passage_by_work: dict[tuple[str, str, int | str], int] = {}
    for index, key in enumerate(work_keys):
        if key is None or key not in retained_work_keys:
            continue
        existing = highest_passage_by_work.get(key)
        if existing is None or passage_scores[index] > passage_scores[existing]:
            highest_passage_by_work[key] = index

    lexical_order = sorted(
        range(len(passages)),
        key=lambda index: (-passage_scores[index], index),
    )
    selected_indices = set(lexical_order[:maximum])
    selected_indices.update(highest_passage_by_work.values())
    return [passage for index, passage in enumerate(passages) if index in selected_indices]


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
    *,
    diagnostics: list[PassageRankDiagnostic] | None = None,
    timings: dict[str, float] | None = None,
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
    ranking_started = time.perf_counter()
    embedding_started = time.perf_counter()
    vectors = np.asarray(
        vectors_fn([clean_claim, *clean_passage_texts]), dtype=np.float32
    )
    embedding_seconds = time.perf_counter() - embedding_started
    logger.debug("Passage embedding batch completed in %.3f seconds", embedding_seconds)
    if vectors.ndim != 2 or vectors.shape[0] != len(passages) + 1:
        raise ValueError("embed_fn must return one vector per input text")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    normalized_vectors = np.zeros_like(vectors)
    np.divide(vectors, norms, out=normalized_vectors, where=norms > 0)
    embedding_scores = normalized_vectors[1:] @ normalized_vectors[0]

    docs = list(_load_nlp().pipe([clean_claim, *clean_passage_texts]))
    claim_lemmas = _content_lemmas(docs[0])

    candidates: list[tuple[int, RankedPassage]] = []
    diagnostic_by_index: dict[int, PassageRankDiagnostic] = {}
    for index, (passage, passage_doc) in enumerate(
        zip(passages, docs[1:], strict=True)
    ):
        embedding_score = float(embedding_scores[index])
        lexical_score = _lexical_score(claim_lemmas, passage_doc)
        raw_relevance = float(
            np.clip(
                _EMBEDDING_WEIGHT * embedding_score
                + _LEXICAL_WEIGHT * lexical_score,
                0.0,
                1.0,
            )
        )
        flags = ["title_only"] if passage.title_only else []
        relevance = raw_relevance * (0.5 if passage.title_only else 1.0)
        ranked_passage = RankedPassage(
            passage=passage,
            relevance=relevance,
            embedding_score=embedding_score,
            lexical_score=lexical_score,
            flags=flags,
            raw_relevance=raw_relevance,
        )
        if raw_relevance >= min_relevance:
            candidates.append((index, ranked_passage))
        else:
            diagnostic_by_index[index] = PassageRankDiagnostic(
                passage=passage,
                relevance=relevance,
                embedding_score=embedding_score,
                lexical_score=lexical_score,
                rank=None,
                disposition="below_min_relevance",
                raw_relevance=raw_relevance,
            )

    candidates.sort(key=lambda item: (-item[1].relevance, item[0]))
    selected: list[RankedPassage] = []
    for index, candidate in candidates:
        if any(
            _is_near_duplicate(candidate.passage.text, kept.passage.text)
            for kept in selected
        ):
            diagnostic_by_index[index] = PassageRankDiagnostic(
                passage=candidate.passage,
                relevance=candidate.relevance,
                embedding_score=candidate.embedding_score,
                lexical_score=candidate.lexical_score,
                rank=None,
                disposition="near_duplicate",
                raw_relevance=candidate.raw_relevance,
            )
            continue
        selected.append(candidate)
        rank = len(selected)
        diagnostic_by_index[index] = PassageRankDiagnostic(
            passage=candidate.passage,
            relevance=candidate.relevance,
            embedding_score=candidate.embedding_score,
            lexical_score=candidate.lexical_score,
            rank=rank,
            disposition="ranked" if rank <= top_k else "outranked",
            raw_relevance=candidate.raw_relevance,
        )
    if diagnostics is not None:
        diagnostics.extend(
            diagnostic_by_index[index] for index in range(len(passages))
        )
    if timings is not None:
        timings["embedding_seconds"] = embedding_seconds
        timings["ranking_seconds"] = (
            time.perf_counter() - ranking_started - embedding_seconds
        )
    return selected[:top_k]
