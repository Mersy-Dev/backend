import logging

from sqlalchemy import select, update

from ..db import SessionLocal
from ..models import Claim, VerificationSession
from .claim_extraction import extract_claims

logger = logging.getLogger(__name__)


def process_session(session_id: str) -> None:
    db = SessionLocal()
    try:
        claimed = db.execute(
            update(VerificationSession)
            .where(
                VerificationSession.id == session_id,
                VerificationSession.status == "pending",
            )
            .values(status="processing")
        )
        if claimed.rowcount != 1:
            db.rollback()
            return

        original_text = db.execute(
            select(VerificationSession.original_text).where(
                VerificationSession.id == session_id
            )
        ).scalar_one_or_none()
        if original_text is None:
            db.rollback()
            return
        db.commit()

        extracted_claims = extract_claims(original_text)
        db.add_all(
            Claim(
                session_id=session_id,
                claim_text=claim.claim_text,
                source_sentence=claim.source_sentence,
                context_sentence=claim.context_sentence,
                position=claim.position,
                is_checkworthy=claim.is_checkworthy,
                skip_reason=claim.skip_reason,
            )
            for claim in extracted_claims
        )
        db.flush()

        completed = db.execute(
            update(VerificationSession)
            .where(
                VerificationSession.id == session_id,
                VerificationSession.status == "processing",
            )
            .values(status="completed")
        )
        if completed.rowcount != 1:
            db.rollback()
            return
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Verification pipeline failed for session_id=%s", session_id)
        try:
            failed = db.execute(
                update(VerificationSession)
                .where(
                    VerificationSession.id == session_id,
                    VerificationSession.status.in_(("pending", "processing")),
                )
                .values(status="failed")
            )
            if failed.rowcount == 1:
                db.commit()
            else:
                db.rollback()
        except Exception:
            db.rollback()
            logger.exception(
                "Could not mark verification session failed for session_id=%s",
                session_id,
            )
    finally:
        db.close()


def recover_interrupted_sessions() -> int:
    with SessionLocal() as db:
        recovered = db.execute(
            update(VerificationSession)
            .where(VerificationSession.status == "processing")
            .values(status="failed")
        )
        count = recovered.rowcount or 0
        db.commit()

    logger.info("Marked %d interrupted verification sessions as failed", count)
    return count
