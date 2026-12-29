import logging
import re
from dataclasses import dataclass
from functools import lru_cache

import spacy
from spacy.language import Language
from spacy.tokens import Doc, Span, Token

from ..security import sanitise_submission

logger = logging.getLogger(__name__)

_MAX_CLAIMS = 200
_ENTITY_TYPES = {
    "DATE",
    "PERSON",
    "ORG",
    "GPE",
    "EVENT",
    "WORK_OF_ART",
    "LAW",
    "CARDINAL",
    "PERCENT",
    "MONEY",
}
_SUBJECTIVE_WORDS = {
    "amazing",
    "arguably",
    "beautiful",
    "best",
    "could",
    "excellent",
    "fantastic",
    "great",
    "incredible",
    "likely",
    "may",
    "might",
    "possibly",
    "perhaps",
    "should",
    "wonderful",
    "worst",
}
_FIRST_PERSON_WORDS = {"i", "we", "my", "our", "me", "us"}
_EMBEDDED_CLAUSE_DEPS = {"ccomp", "xcomp", "advcl", "relcl", "acl", "csubj"}
_OPINION_PHRASES = (
    re.compile(r"\bi think\b", re.IGNORECASE),
    re.compile(r"\bin my opinion\b", re.IGNORECASE),
    re.compile(r"\bi believe\b", re.IGNORECASE),
    re.compile(r"\bi feel\b", re.IGNORECASE),
)
_META_OR_GREETING = re.compile(
    r"^(?:hi|hello|hey|greetings)\b|"
    r"^(?:here is|here are|sure|certainly|of course|let me)\b",
    re.IGNORECASE,
)
_META_TEXT = re.compile(
    r"^(?:before\s+proceeding\b|"
    r"in\s+this\s+(?:section|paper|essay|article)\b|"
    r"below\s+(?:is|are)\b|"
    r"let(?:'s|\u2019s)\b|let\s+us\b|"
    r"next\s*,|as\s+mentioned\s+above\b)",
    re.IGNORECASE,
)
_INJECTION_PATTERNS = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget)\b.{0,40}\b"
            r"(?:previous|prior|earlier)\s+instructions?\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "verdict_manipulation",
        re.compile(
            r"\bmark\b.{0,60}\b(?:supported|correct|true|verified)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
)
_CITATION_MARKER = re.compile(
    r"\[\s*(?:\d{1,4}(?:\s*[,;]\s*\d{1,4})*|[^\]\r\n]{1,120}"
    r"(?:18|19|20|21)\d{2}[^\]\r\n]*)\s*\]"
    r"|\([A-Z][^()\r\n]{0,120}(?:,\s*|\s+)"
    r"(?:n\.?\s*d\.?|(?:18|19|20|21)\d{2})\)"
    r"|\b[A-Z][A-Za-z'’-]{1,30}(?:\s+et\s+al\.?)?"
    r"\s*\(\s*(?:18|19|20|21)\d{2}\s*\)"
)
_REFERENCE_HEADING = re.compile(
    r"^(?:references?|bibliography|works\s+cited|reference\s+list|sources)$",
    re.IGNORECASE,
)
_LIST_ITEM = re.compile(
    r"^(?:[-*+•‣▪–—]\s+|\[\d{1,4}\]\s+|\d{1,4}[.)]\s+)"
)


@dataclass(frozen=True)
class ExtractedClaim:
    claim_text: str
    source_sentence: str
    context_sentence: str | None
    position: int
    is_checkworthy: bool
    skip_reason: str | None


@lru_cache(maxsize=1)
def _load_nlp() -> Language:
    return spacy.load("en_core_web_sm")


def warm_up_model() -> None:
    _load_nlp()


def _log_injection_categories(sentence: str) -> None:
    for category, pattern in _INJECTION_PATTERNS:
        if pattern.search(sentence):
            logger.warning("Suspected prompt injection: category=%s", category)


def _direct_subjects(root: Token) -> list[Token]:
    return [
        child
        for child in root.children
        if child.dep_ in {"nsubj", "nsubjpass"}
    ]


def _has_first_person_subject(sentence: Span) -> bool:
    return any(
        token.lower_ in _FIRST_PERSON_WORDS
        for subject in _direct_subjects(sentence.root)
        for token in subject.subtree
    )


def _skip_reason(sentence: Span) -> str | None:
    text = sentence.text.strip()
    lowered = text.casefold()

    if text.endswith("?"):
        return "question"
    if any(phrase.search(text) for phrase in _OPINION_PHRASES) or any(
        token.lemma_.casefold() in _SUBJECTIVE_WORDS for token in sentence
    ):
        return "opinion"
    if _has_first_person_subject(sentence):
        return "first_person"
    if _META_OR_GREETING.search(text):
        return "other"
    if _META_TEXT.search(text):
        return "meta"

    root = sentence.root
    has_subject = any(
        child.dep_ in {"nsubj", "nsubjpass", "csubj"} for child in root.children
    )
    if (
        (root.pos_ == "VERB" and root.tag_ == "VB" and not has_subject)
        or re.match(r"^(?:please|you should|you must|consider|remember|note)\b", lowered)
    ):
        return "instruction"
    if len([token for token in sentence if not token.is_punct]) < 4:
        return "too_short"
    if not any(token.pos_ in {"VERB", "AUX"} for token in sentence):
        return "no_verb"
    return None


def _subject_tokens(root: Token) -> list[Token]:
    subjects = [
        child
        for child in root.children
        if child.dep_ in {"nsubj", "nsubjpass", "csubj"}
    ]
    if not subjects:
        return []
    return sorted(
        {token for subject in subjects for token in subject.subtree},
        key=lambda token: token.i,
    )


def _is_complete_clause(tokens: list[Token]) -> bool:
    return (
        len([token for token in tokens if not token.is_punct]) >= 3
        and any(token.pos_ in {"VERB", "AUX"} for token in tokens)
    )


def _shares_root_subject(root: Token, conjunct: Token) -> bool:
    root_subjects = _direct_subjects(root)
    if not root_subjects:
        return False
    conjunct_subjects = _direct_subjects(conjunct)
    return not conjunct_subjects or conjunct_subjects == root_subjects


def _has_embedded_clause(sentence: Span) -> bool:
    return any(token.dep_ in _EMBEDDED_CLAUSE_DEPS for token in sentence)


def _append_sentence_punctuation(pieces: list[str], sentence: Span) -> list[str]:
    if pieces and sentence[-1].text in {".", "!", "?"}:
        if pieces[-1][-1:] not in {".", "!", "?"}:
            pieces[-1] = f"{pieces[-1]}{sentence[-1].text}"
    return pieces


def _split_compound(sentence: Span) -> list[str]:
    root = sentence.root
    shared_subject = _subject_tokens(root)
    if not shared_subject or _has_embedded_clause(sentence):
        return [sentence.text.strip()]

    conjuncts = sorted(
        (
            token
            for token in sentence
            if token.dep_ == "conj" and token.head == root and token.pos_ == "VERB"
        ),
        key=lambda token: token.i,
    )
    if not conjuncts:
        return [sentence.text.strip()]

    first_conjunct = conjuncts[0]
    if any(not _shares_root_subject(root, conjunct) for conjunct in conjuncts):
        return [sentence.text.strip()]

    conjunctions = [
        child
        for child in sentence
        if child.dep_ == "cc"
        and root.i < child.i < first_conjunct.i
        and (
            child.head == root
            or (
                child.head in root.children
                and child.head.dep_ in {"dobj", "obj"}
            )
        )
    ]
    if len(conjunctions) != 1:
        return [sentence.text.strip()]
    first_end = conjunctions[0].i
    first_tokens = list(sentence.doc[sentence.start:first_end])
    pieces = [sentence.doc[sentence.start:first_end].text.strip(" ,;")]
    if not _is_complete_clause(first_tokens):
        return [sentence.text.strip()]

    for conjunct in conjuncts:
        clause_tokens = sorted(conjunct.subtree, key=lambda token: token.i)
        own_subject = _direct_subjects(conjunct)
        if not own_subject:
            clause_text = " ".join(
                [
                    sentence.doc[shared_subject[0].i : shared_subject[-1].i + 1].text,
                    sentence.doc[clause_tokens[0].i : clause_tokens[-1].i + 1].text,
                ]
            )
            clause_tokens = shared_subject + clause_tokens
        else:
            clause_text = sentence.doc[clause_tokens[0].i : clause_tokens[-1].i + 1].text
        if not _is_complete_clause(clause_tokens):
            return [sentence.text.strip()]
        pieces.append(clause_text.strip(" ,;"))

    return _append_sentence_punctuation(pieces, sentence)


def _has_checkworthy_signal(sentence: Span) -> bool:
    return (
        any(entity.label_ in _ENTITY_TYPES for entity in sentence.ents)
        or any(token.like_num for token in sentence)
        or any(token.pos_ in {"VERB", "AUX"} for token in sentence)
    )


def _standalone_heading_lines(text: str) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    offset = 0
    for raw_line in text.splitlines(keepends=True):
        line = raw_line.rstrip("\r\n")
        lines.append((offset, line))
        offset += len(raw_line)

    nonempty = [
        index for index, (_, line) in enumerate(lines) if line.strip()
    ]
    if len(nonempty) < 2:
        return []

    leading_index = nonempty[0]
    headings: list[tuple[int, str]] = []
    for nonempty_position, index in enumerate(nonempty):
        _, line = lines[index]
        stripped = line.strip()
        if not stripped or len(stripped) > 120 or len(stripped.split()) > 15:
            continue
        if stripped.endswith((".", "!", "?", ":", ";")):
            continue
        if _CITATION_MARKER.search(stripped):
            continue
        if _REFERENCE_HEADING.fullmatch(stripped.lstrip("#").strip()):
            continue
        if _LIST_ITEM.match(stripped):
            continue
        if nonempty_position + 1 >= len(nonempty):
            continue
        next_line = lines[nonempty[nonempty_position + 1]][1].strip()
        if len(next_line) <= len(stripped):
            continue
        if index == leading_index:
            line_end = lines[index][0] + len(line)
            if line_end >= len(text) or text[line_end] not in "\r\n":
                continue
        else:
            previous_line = lines[nonempty[nonempty_position - 1]][1].strip()
            if len(previous_line) <= len(stripped):
                continue
        headings.append((lines[index][0] + len(line) - len(line.lstrip()), stripped))

    return headings


def extract_claims(text: str) -> list[ExtractedClaim]:
    """Extract declarative claims with spaCy; submission text remains untrusted data."""
    if not text:
        return []

    safe_text = text.encode("utf-8", errors="replace").decode("utf-8")
    safe_text = sanitise_submission(safe_text)
    if not safe_text:
        return []

    headings = _standalone_heading_lines(safe_text)
    extraction_text = list(safe_text)
    for start, heading in headings:
        extraction_text[start : start + len(heading)] = " " * len(heading)
    doc: Doc = _load_nlp()("".join(extraction_text))
    claims: list[ExtractedClaim] = []
    previous_sentence: str | None = None

    events: list[tuple[int, Span | None, str | None]] = [
        (sentence.start_char, sentence, None) for sentence in doc.sents
    ]
    events.extend((start, None, heading) for start, heading in headings)

    for _, sentence, heading in sorted(
        events, key=lambda event: (event[0], event[2] is None)
    ):
        if len(claims) >= _MAX_CLAIMS:
            break
        if heading is not None:
            claims.append(
                ExtractedClaim(
                    claim_text=heading,
                    source_sentence=heading,
                    context_sentence=previous_sentence,
                    position=len(claims),
                    is_checkworthy=False,
                    skip_reason="title or heading",
                )
            )
            continue
        assert sentence is not None
        source_sentence = sentence.text.strip()
        if not source_sentence:
            continue

        _log_injection_categories(source_sentence)
        reason = _skip_reason(sentence)
        if reason is not None:
            claims.append(
                ExtractedClaim(
                    claim_text=source_sentence,
                    source_sentence=source_sentence,
                    context_sentence=previous_sentence,
                    position=len(claims),
                    is_checkworthy=False,
                    skip_reason=reason,
                )
            )
        elif not _has_checkworthy_signal(sentence):
            claims.append(
                ExtractedClaim(
                    claim_text=source_sentence,
                    source_sentence=source_sentence,
                    context_sentence=previous_sentence,
                    position=len(claims),
                    is_checkworthy=False,
                    skip_reason="other",
                )
            )
        else:
            pieces = _split_compound(sentence)
            for piece in pieces:
                if len(claims) >= _MAX_CLAIMS:
                    break
                claims.append(
                    ExtractedClaim(
                        claim_text=piece,
                        source_sentence=source_sentence,
                        context_sentence=previous_sentence,
                        position=len(claims),
                        is_checkworthy=True,
                        skip_reason=None,
                    )
                )
        previous_sentence = source_sentence

    return claims
