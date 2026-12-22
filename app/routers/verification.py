from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..limiter import limiter
from ..models import Claim, EvidenceSource, User, VerificationSession
from ..schemas import (
    ClaimEvidenceOut,
    ClaimOut,
    SessionDetailOut,
    SessionOut,
    SubmissionIn,
)
from ..security import sanitise_submission
from ..services.pipeline import process_session
from ..services.retrieval_limits import search_submission_quota

router = APIRouter(prefix="/api/verification", tags=["verification"])


def _owned_session(db: Session, session_id: str, user: User) -> VerificationSession:
    s = db.get(VerificationSession, session_id)
    # 404 (not 403) so other students' session IDs cannot be probed.
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Verification session not found")
    return s


@router.post("/submit", response_model=SessionOut, status_code=201)
@limiter.limit("20/hour")
def submit(
    request: Request,
    body: SubmissionIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    text = sanitise_submission(body.text)
    if len(text) < 20:
        raise HTTPException(422, "Submission is too short after cleaning")
    reservation = None
    if body.search_external_sources:
        reservation = search_submission_quota.reserve(user.id)
        if reservation is None:
            raise HTTPException(
                429,
                "External-search limit reached (10 submissions per 24 hours).",
            )
    s = VerificationSession(user_id=user.id, title=body.title, subject=body.subject, original_text=text)
    try:
        db.add(s)
        db.commit()
    except Exception:
        if reservation is not None:
            search_submission_quota.release(user.id, reservation)
        raise
    background_tasks.add_task(
        process_session, s.id, body.search_external_sources
    )
    return s


@router.get("/history", response_model=list[SessionOut])
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(VerificationSession).where(VerificationSession.user_id == user.id).order_by(VerificationSession.created_at.desc())
    return db.scalars(q).all()


@router.get("/{session_id}/claims", response_model=list[ClaimOut])
def session_claims(
    session_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _owned_session(db, session_id, user)
    q = (
        select(Claim)
        .where(Claim.session_id == session_id)
        .order_by(Claim.position.asc())
    )
    return db.scalars(q).all()


@router.get("/{session_id}/evidence", response_model=list[ClaimEvidenceOut])
def session_evidence(
    session_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _owned_session(db, session_id, user)
    claims = db.scalars(
        select(Claim)
        .where(Claim.session_id == session_id)
        .order_by(Claim.position.asc())
    ).all()
    evidence_rows = db.scalars(
        select(EvidenceSource)
        .join(Claim, EvidenceSource.claim_id == Claim.id)
        .where(Claim.session_id == session_id)
        .order_by(Claim.position.asc(), EvidenceSource.rank.asc())
    ).all()
    evidence_by_claim: dict[str, list[EvidenceSource]] = {}
    for evidence in evidence_rows:
        evidence_by_claim.setdefault(evidence.claim_id, []).append(evidence)
    return [
        {
            "claim_id": claim.id,
            "claim_status": claim.status,
            "evidence": evidence_by_claim.get(claim.id, []),
        }
        for claim in claims
    ]


@router.get("/{session_id}", response_model=SessionDetailOut)
def get_session(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _owned_session(db, session_id, user)


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned_session(db, session_id, user))
    db.commit()
