from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from .config import settings


class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=10, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    model_config = {"from_attributes": True}


class SubmissionIn(BaseModel):
    text: str = Field(min_length=20)
    title: str | None = Field(default=None, max_length=200)
    subject: str | None = Field(default=None, max_length=100)
    search_external_sources: bool = False
    check_references: bool = False

    @field_validator("text")
    @classmethod
    def _max_len(cls, v: str) -> str:
        if len(v) > settings.max_submission_chars:
            raise ValueError(f"Text exceeds {settings.max_submission_chars} characters")
        return v


class SessionOut(BaseModel):
    id: str
    title: str | None
    subject: str | None
    status: str
    created_at: datetime
    model_config = {"from_attributes": True}


class SessionDetailOut(SessionOut):
    original_text: str


class ClaimCitationOut(BaseModel):
    id: str
    claim_id: str
    raw_marker: str
    authors: list[str]
    year: int | None
    model_config = {"from_attributes": True}


class ClaimOut(BaseModel):
    id: str
    session_id: str
    claim_text: str
    source_sentence: str
    context_sentence: str | None
    position: int
    is_checkworthy: bool
    skip_reason: str | None
    status: str
    created_at: datetime
    claim_citations: list[ClaimCitationOut] = Field(default_factory=list)
    model_config = {"from_attributes": True}


class EvidenceSourceOut(BaseModel):
    id: str
    claim_id: str
    source_api: Literal["crossref", "openalex", "semantic_scholar", "europe_pmc"]
    external_id: str
    title: str
    authors: list[str]
    institution: str | None
    venue: str | None
    year: int | None
    doi: str | None
    url: str | None
    passage_text: str | None
    passage_origin: str
    passage_section_name: str | None
    relevance_score: float | None
    credibility_score: float | None
    credibility_reason: str | None
    work_type: str | None
    cited_by_count: int | None
    is_retracted: bool
    also_found_in: list[Literal["crossref", "openalex", "semantic_scholar", "europe_pmc"]]
    embedding_score: float | None
    lexical_score: float | None
    flags: list[str]
    title_only: bool
    matches_cited_hint: bool
    rank: int
    retrieved_at: datetime
    model_config = {"from_attributes": True}


class ClaimEvidenceOut(BaseModel):
    claim_id: str
    claim_status: str
    evidence: list[EvidenceSourceOut]


class AcademicReferenceOut(BaseModel):
    id: str
    session_id: str
    position: int
    raw_text: str
    parsed_authors: list[str]
    parsed_title: str | None
    parsed_venue: str | None
    parsed_year: int | None
    parsed_doi: str | None
    parse_quality: str
    match_status: str | None
    matched_record: dict | None
    field_checks: list[dict]
    flags: list[str]
    in_text_markers: list[str]
    notes: str | None
    created_at: datetime
    model_config = {"from_attributes": True}


class ReferencesOut(BaseModel):
    references_status: str
    counts: dict[str, int]
    references: list[AcademicReferenceOut]
