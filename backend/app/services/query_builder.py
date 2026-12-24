from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import TypedDict

from spacy.tokens import Doc, Token

from ..security import sanitise_submission
from .claim_extraction import _load_nlp

_NAME = r"[^\W\d_][\w'’\-]*"
_AUTHOR_GROUP = rf"{_NAME}(?:\s+(?:&|and)\s+{_NAME})*(?:\s+et\s+al\.?)?"
_YEAR = r"(?P<year>(?:18|19|20|21)\d{2}[a-z]?)"
_PARENTHETICAL_CITATION = re.compile(
    rf"\((?P<authors>{_AUTHOR_GROUP})\s*,\s*{_YEAR}\)",
    re.IGNORECASE,
)
_NARRATIVE_CITATION = re.compile(
    rf"(?P<authors>{_NAME}\s+et\s+al\.?)\s*\({_YEAR}\)",
    re.IGNORECASE,
)
_NUMBERED_CITATION = re.compile(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]")
_CITATION_PATTERNS = (
    _NARRATIVE_CITATION,
    _PARENTHETICAL_CITATION,
    _NUMBERED_CITATION,
)
_FILLER_WORDS = {"also", "certain", "significant", "various"}
_ENTITY_LABELS = {"PERSON", "ORG", "GPE", "WORK_OF_ART", "LAW"}
_MODIFIER_DEPS = {"amod", "compound"}
_MAX_KEYWORD_TOKENS = 10
_MAX_KEYWORD_LENGTH = 120
_MAX_NATURAL_LENGTH = 200
_QUOTE_CHARACTERS = '"“”„‟'
_GENERIC_NOUNS = {
    "conference",
    "workshop",
    "symposium",
    "summit",
    "meeting",
    "project",
    "programme",
    "program",
    "study",
    "paper",
    "report",
    "event",
    "initiative",
    "department",
}


class CitationHint(TypedDict):
    authors: str
    year: int | None
    raw: str


@dataclass(frozen=True)
class QuerySet:
    keyword_query: str
    generic_query: str
    natural_query: str
    citation_hints: list[CitationHint]


def _clean_claim_text(claim_text: str) -> str:
    safe_text = claim_text.encode("utf-8", errors="replace").decode("utf-8")
    safe_text = sanitise_submission(safe_text)
    safe_text = "".join(
        " " if unicodedata.category(character) == "Cc" else character
        for character in safe_text
    )
    return re.sub(r"\s+", " ", safe_text).strip()


def _citation_matches(
    text: str,
) -> list[tuple[int, int, str, CitationHint]]:
    matches: list[tuple[int, int, str, CitationHint]] = []
    for pattern in _CITATION_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0)
            if pattern is _NUMBERED_CITATION:
                hint = CitationHint(authors="", year=None, raw=raw)
            else:
                year_text = match.group("year")
                hint = CitationHint(
                    authors=match.group("authors").strip(),
                    year=int(year_text[:4]),
                    raw=raw,
                )
            matches.append((match.start(), match.end(), raw, hint))

    matches.sort(key=lambda item: (item[0], item[1]))
    non_overlapping: list[tuple[int, int, str, CitationHint]] = []
    last_end = -1
    for match in matches:
        if match[0] >= last_end:
            non_overlapping.append(match)
            last_end = match[1]
    return non_overlapping


def _remove_citations(
    text: str,
) -> tuple[str, list[CitationHint]]:
    matches = _citation_matches(text)
    if not matches:
        return text, []

    pieces: list[str] = []
    hints: list[CitationHint] = []
    last_end = 0
    for start, end, _raw, hint in matches:
        pieces.append(text[last_end:start])
        hints.append(hint)
        last_end = end
    pieces.append(text[last_end:])
    query_text = re.sub(r"\s+", " ", "".join(pieces)).strip()
    query_text = re.sub(r"\s+([,.;:!?])", r"\1", query_text)
    return query_text, hints


def _truncate_natural_query(text: str) -> str:
    if len(text) <= _MAX_NATURAL_LENGTH:
        return text

    content_limit = _MAX_NATURAL_LENGTH - 3
    boundary = text.rfind(" ", 0, content_limit + 1)
    if boundary <= 0:
        boundary = content_limit
    return f"{text[:boundary].rstrip(' ,;:')}..."


def _is_take_place_object(token: Token) -> bool:
    return (
        token.lower_ == "place"
        and token.dep_ in {"dobj", "obj"}
        and token.head.lemma_ == "take"
    )


def _keyword_candidates(doc: Doc) -> list[tuple[int, int, str]]:
    candidates: list[tuple[int, int, str]] = []
    for entity in doc.ents:
        if entity.label_ not in _ENTITY_LABELS:
            continue
        entity_terms = [
            token.text
            for token in entity
            if (token.is_alpha or token.like_num)
            and not token.is_stop
            and token.pos_ != "DET"
            and token.lower_ not in _FILLER_WORDS
        ]
        if entity_terms:
            candidates.append((entity.start, 0, " ".join(entity_terms)))

    token_index = 0
    while token_index < len(doc):
        token = doc[token_index]
        if not token.like_num:
            token_index += 1
            continue
        number_tokens = [token]
        token_index += 1
        while token_index < len(doc) and doc[token_index].like_num:
            number_tokens.append(doc[token_index])
            token_index += 1
        candidates.append(
            (
                number_tokens[0].i,
                1,
                " ".join(number.text for number in number_tokens),
            )
        )

    for chunk in doc.noun_chunks:
        head = chunk.root
        if (
            head.pos_ not in {"NOUN", "PROPN", "NUM"}
            or head.is_stop
            or head.lower_ in _FILLER_WORDS
        ):
            continue
        phrase_tokens = [
            token
            for token in chunk
            if (token == head or _is_head_modifier(token, head))
            and not _is_take_place_object(token)
        ]
        phrase_words = [
            token.text
            for token in phrase_tokens
            if not token.is_stop
            and token.pos_ != "DET"
            and token.lower_ not in _FILLER_WORDS
        ]
        if phrase_words:
            candidates.append((chunk.start, 2, " ".join(phrase_words)))

    candidates.sort(key=lambda item: (item[1], item[0]))
    return candidates


def _is_head_modifier(token: Token, head: Token) -> bool:
    current = token
    while current != head:
        if current.dep_ not in _MODIFIER_DEPS:
            return False
        current = current.head
    return True


def _keyword_query(
    doc: Doc,
    *,
    include_generic_nouns: bool,
    quote_phrases: bool,
) -> str:
    terms: list[str] = []
    seen_terms: set[str] = set()
    seen_words: set[str] = set()
    token_count = 0

    for _position, _priority, raw_term in _keyword_candidates(doc):
        unquoted_term = "".join(
            character for character in raw_term if character not in _QUOTE_CHARACTERS
        )
        words = re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", unquoted_term, flags=re.UNICODE)
        if not include_generic_nouns:
            words = [
                word for word in words if word.casefold() not in _GENERIC_NOUNS
            ]
        term = re.sub(r"\s+", " ", " ".join(words)).strip()
        if not term:
            continue
        term_words = {
            word.casefold()
            for word in re.findall(r"[^\W_]+", term, flags=re.UNICODE)
        }
        normalized = term.casefold()
        if (
            normalized in seen_terms
            or not term_words
            or term_words.issubset(seen_words)
            or len(term) > _MAX_KEYWORD_LENGTH
        ):
            continue
        contains_generic_noun = bool(term_words & _GENERIC_NOUNS)
        query_term = (
            f'"{term}"'
            if quote_phrases and " " in term and not contains_generic_noun
            else term
        )
        candidate = " ".join((*terms, query_term))
        if len(candidate) > _MAX_KEYWORD_LENGTH:
            continue
        term_token_count = len(term.split())
        if token_count + term_token_count > _MAX_KEYWORD_TOKENS:
            continue

        terms.append(query_term)
        seen_terms.add(normalized)
        seen_words.update(term_words)
        token_count += term_token_count
    return " ".join(terms)


def build_queries(claim_text: str) -> QuerySet:
    """Build claim-only source queries and citation hints without external I/O."""
    clean_text = _clean_claim_text(claim_text)
    query_text, citation_hints = _remove_citations(clean_text)
    natural_query = _truncate_natural_query(
        "".join(
            character
            for character in query_text
            if character not in _QUOTE_CHARACTERS
        )
    )
    if not query_text:
        return QuerySet(
            keyword_query="",
            generic_query="",
            natural_query="",
            citation_hints=citation_hints,
        )

    doc = _load_nlp()(query_text)
    return QuerySet(
        keyword_query=_keyword_query(
            doc,
            include_generic_nouns=False,
            quote_phrases=True,
        ),
        generic_query=_keyword_query(
            doc,
            include_generic_nouns=True,
            quote_phrases=False,
        ),
        natural_query=natural_query,
        citation_hints=citation_hints,
    )
