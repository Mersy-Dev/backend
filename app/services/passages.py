from __future__ import annotations

from dataclasses import dataclass

from .sources.base import SourceApi, SourceRecord, sanitize_api_text
from .claim_extraction import _load_nlp

_MAX_PASSAGE_LENGTH = 600
_MIN_PASSAGE_LENGTH = 30
_MAX_SOURCE_TEXT_LENGTH = 100_000


@dataclass(frozen=True)
class SourceReference:
    external_id: str
    source_api: SourceApi


@dataclass(frozen=True)
class Passage:
    text: str
    source_ref: SourceReference
    sentence_start: int
    title_only: bool
    sentence_count: int = 1
    origin: str = "abstract"
    section_name: str | None = None


def _truncate_at_word_boundary(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    boundary = text.rfind(" ", 0, limit + 1)
    if boundary < 1:
        boundary = limit
    return text[:boundary].rstrip()


def _source_ref(record: SourceRecord) -> SourceReference:
    return SourceReference(
        external_id=record.external_id,
        source_api=record.source_api,
    )


def extract_passages(
    record: SourceRecord, max_passages: int = 8
) -> list[Passage]:
    """Create short, untrusted text windows from a source abstract or title."""
    if type(max_passages) is not int or max_passages < 0:
        raise ValueError("max_passages must be a non-negative integer")
    if max_passages == 0:
        return []

    reference = _source_ref(record)
    abstract_value = record.abstract if isinstance(record.abstract, str) else ""
    abstract = sanitize_api_text(abstract_value, _MAX_SOURCE_TEXT_LENGTH)
    if not abstract:
        title_value = record.title if isinstance(record.title, str) else ""
        title = sanitize_api_text(title_value, _MAX_SOURCE_TEXT_LENGTH)
        title = _truncate_at_word_boundary(title, _MAX_PASSAGE_LENGTH)
        if not title:
            return []
        return [
            Passage(
                text=title,
                source_ref=reference,
                sentence_start=0,
                title_only=True,
                sentence_count=1,
                origin="title",
                section_name=None,
            )
        ]

    sentences = [
        sentence.text.strip()
        for sentence in _load_nlp()(abstract).sents
        if sentence.text.strip()
    ]
    passages: list[Passage] = []
    for start in range(len(sentences)):
        if len(passages) >= max_passages:
            break
        window = " ".join(sentences[start : start + 2])
        text = _truncate_at_word_boundary(window, _MAX_PASSAGE_LENGTH)
        if len(text) < _MIN_PASSAGE_LENGTH:
            continue
        passages.append(
            Passage(
                text=text,
                source_ref=reference,
                sentence_start=start,
                title_only=False,
                sentence_count=min(2, len(sentences) - start),
                origin="full_text" if record.is_snippet else "abstract",
                section_name=None,
            )
        )
    return passages
