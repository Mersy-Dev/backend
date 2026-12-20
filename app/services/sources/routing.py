from __future__ import annotations

import re

_BIOMEDICAL_TERMS = frozenset(
    {
        "disease",
        "diseases",
        "health",
        "medical",
        "medicine",
        "clinical",
        "patient",
        "patients",
        "drug",
        "drugs",
        "vaccine",
        "vaccines",
        "malaria",
        "infection",
        "infections",
        "hospital",
        "hospitals",
        "nutrition",
        "epidemic",
        "epidemics",
        "symptom",
        "symptoms",
        "treatment",
        "treatments",
        "therapy",
        "therapies",
        "diagnosis",
        "diagnostic",
        "clinical",
        "virus",
        "viral",
        "bacteria",
        "cancer",
        "mortality",
        "maternal",
        "public health",
    }
)
_WORD_PATTERN = re.compile(r"[a-z]+")


def is_biomedical(claim_text: str, subject: str | None) -> bool:
    """Heuristic source routing; evaluate and tune the keyword list in Phase 8."""
    if isinstance(subject, str) and subject.strip().casefold() == "medicine":
        return True
    words = set(_WORD_PATTERN.findall(claim_text.casefold()))
    if words.intersection(_BIOMEDICAL_TERMS):
        return True
    return "public health" in claim_text.casefold()
