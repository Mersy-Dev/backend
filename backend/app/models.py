import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now():
    return datetime.now(timezone.utc)


def _uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="student")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    sessions: Mapped[list["VerificationSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class VerificationSession(Base):
    __tablename__ = "verification_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    original_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|processing|completed|failed
    check_references: Mapped[bool] = mapped_column(Boolean, default=False)
    references_status: Mapped[str] = mapped_column(
        String(20), default="not_requested"
    )  # not_requested|pending|processing|done|failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    user: Mapped[User] = relationship(back_populates="sessions")
    claims: Mapped[list["Claim"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    academic_references: Mapped[list["AcademicReference"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("verification_sessions.id", ondelete="CASCADE"), index=True
    )
    claim_text: Mapped[str] = mapped_column(Text)
    source_sentence: Mapped[str] = mapped_column(Text)
    context_sentence: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer)
    is_checkworthy: Mapped[bool] = mapped_column(Boolean)
    skip_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="extracted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    session: Mapped[VerificationSession] = relationship(back_populates="claims")
    evidence_sources: Mapped[list["EvidenceSource"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    claim_citations: Mapped[list["ClaimCitation"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )


class ClaimCitation(Base):
    __tablename__ = "claim_citations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    claim_id: Mapped[str] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), index=True
    )
    raw_marker: Mapped[str] = mapped_column(String(600))
    authors: Mapped[list[str]] = mapped_column(JSON, default=list)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    claim: Mapped[Claim] = relationship(back_populates="claim_citations")


class AcademicReference(Base):
    __tablename__ = "academic_references"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "position", name="uq_academic_references_session_position"
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("verification_sessions.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    raw_text: Mapped[str] = mapped_column(Text)
    parsed_authors: Mapped[list[str]] = mapped_column(JSON, default=list)
    parsed_title: Mapped[str | None] = mapped_column(String(600), nullable=True)
    parsed_venue: Mapped[str | None] = mapped_column(String(600), nullable=True)
    parsed_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parsed_doi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    parse_quality: Mapped[str] = mapped_column(String(20), default="minimal")
    match_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    matched_record: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    field_checks: Mapped[list[dict]] = mapped_column(JSON, default=list)
    flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    in_text_markers: Mapped[list[str]] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    session: Mapped[VerificationSession] = relationship(
        back_populates="academic_references"
    )


class EvidenceSource(Base):
    __tablename__ = "evidence_sources"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    claim_id: Mapped[str] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), index=True
    )
    source_api: Mapped[str] = mapped_column(String(32))
    external_id: Mapped[str] = mapped_column(String(500))
    title: Mapped[str] = mapped_column(String(500))
    authors: Mapped[list[str]] = mapped_column(JSON, default=list)
    institution: Mapped[str | None] = mapped_column(String(500), nullable=True)
    venue: Mapped[str | None] = mapped_column(String(500), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    doi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    passage_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    passage_origin: Mapped[str] = mapped_column(String(32), default="abstract")
    passage_section_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    credibility_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    credibility_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    work_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cited_by_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_retracted: Mapped[bool] = mapped_column(Boolean, default=False)
    also_found_in: Mapped[list[str]] = mapped_column(JSON, default=list)
    embedding_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    lexical_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    title_only: Mapped[bool] = mapped_column(Boolean, default=False)
    matches_cited_hint: Mapped[bool] = mapped_column(Boolean, default=False)
    rank: Mapped[int] = mapped_column(Integer, default=0)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    claim: Mapped[Claim] = relationship(back_populates="evidence_sources")
