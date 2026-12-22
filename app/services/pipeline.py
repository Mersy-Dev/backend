import logging
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait

from sqlalchemy import select, update

from ..config import settings
from ..db import SessionLocal
from ..ml.embedding_model import (
    EmbeddingUnavailableError,
    warm_up_embedding_model,
)
from ..models import Claim, EvidenceSource, VerificationSession
from .claim_extraction import extract_claims
from .evidence_retrieval import (
    EmbedFunction,
    EnrichmentFunction,
    RankedEvidence,
    RetrievalResult,
    SearchFunction,
    SemanticScholarSessionCircuit,
    create_default_retrieval_dependencies,
    retrieve_for_claim,
)
from .retrieval_limits import retrieval_session_slot

logger = logging.getLogger(__name__)
_MAX_CONCURRENT_CLAIMS = 3


def _persist_ranked_evidence(
    db, claim_id: str, ranked_evidence: list[RankedEvidence]
) -> None:
    for item in ranked_evidence:
        record = item.record
        db.add(
            EvidenceSource(
                claim_id=claim_id,
                source_api=record.source_api,
                external_id=record.external_id,
                title=record.title,
                authors=list(record.authors),
                institution=record.institution,
                venue=record.venue,
                year=record.year,
                doi=record.doi,
                url=record.url,
                passage_text="\n\n".join(
                    [item.passage.text]
                    + [passage.text for passage in item.additional_passages]
                ),
                passage_origin=item.passage.origin,
                passage_section_name=item.passage.section_name,
                relevance_score=item.relevance,
                credibility_score=item.credibility_score,
                credibility_reason=item.credibility_reason,
                work_type=record.work_type,
                cited_by_count=record.cited_by_count,
                is_retracted=record.is_retracted is True,
                also_found_in=list(record.also_found_in),
                embedding_score=item.embedding_score,
                lexical_score=item.lexical_score,
                flags=list(item.flags),
                title_only=item.passage.title_only,
                matches_cited_hint=item.matches_cited_hint,
                rank=item.rank,
            )
        )


def _retrieve_claim_before_deadline(
    claim_text: str,
    subject: str | None,
    search_fns: dict[str, SearchFunction],
    embed_fn: EmbedFunction,
    enrich_fn: EnrichmentFunction,
    deadline: float,
    semantic_scholar_circuit: SemanticScholarSessionCircuit,
) -> RetrievalResult | None:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None
    return retrieve_for_claim(
        claim_text,
        subject,
        search_fns=search_fns,
        embed_fn=embed_fn,
        enrich_fn=enrich_fn,
        time_budget_seconds=remaining,
        semantic_scholar_circuit=semantic_scholar_circuit,
    )


def _mark_claim_failed(db, claim_id: str, code: str) -> None:
    db.rollback()
    claim = db.get(Claim, claim_id)
    if claim is not None:
        claim.status = "failed"
        db.commit()
    logger.warning("Claim retrieval failed: code=%s", code)


def _retrieve_claims(db, session_id: str, subject: str | None) -> None:
    claims = db.scalars(
        select(Claim)
        .where(Claim.session_id == session_id, Claim.is_checkworthy.is_(True))
        .order_by(Claim.position.asc())
    ).all()
    maximum = max(0, settings.max_claims_retrieval)
    claims_to_retrieve = claims[:maximum]
    if not claims_to_retrieve:
        return

    with retrieval_session_slot():
        session_started = time.monotonic()
        deadline = session_started + settings.retrieval_session_budget_seconds
        if deadline <= session_started:
            return
        try:
            search_fns, embed_fn, enrich_fn = (
                create_default_retrieval_dependencies()
            )
        except Exception:
            for claim in claims_to_retrieve:
                _mark_claim_failed(db, claim.id, "retrieval_failed")
            return

        embedding_warmup_started = time.perf_counter()
        try:
            warm_up_embedding_model()
        except EmbeddingUnavailableError:
            logger.warning(
                "Embedding model warm-up failed after %.3f seconds; retrieval will continue",
                time.perf_counter() - embedding_warmup_started,
            )
        else:
            logger.debug(
                "Session embedding warm-up completed in %.3f seconds",
                time.perf_counter() - embedding_warmup_started,
            )

        pool_size = min(_MAX_CONCURRENT_CLAIMS, len(claims_to_retrieve))
        semantic_scholar_circuit = SemanticScholarSessionCircuit()
        futures: dict[Future, int] = {}
        outcomes: dict[int, tuple[str, RetrievalResult | None]] = {}
        next_claim_index = 0
        next_persist_index = 0

        def persist_ready_outcomes() -> None:
            nonlocal next_persist_index
            while next_persist_index in outcomes:
                claim = claims_to_retrieve[next_persist_index]
                outcome, value = outcomes.pop(next_persist_index)
                if outcome == "deferred":
                    claim.status = "extracted"
                    db.commit()
                elif outcome == "embedding_unavailable":
                    _mark_claim_failed(db, claim.id, outcome)
                elif outcome == "retrieval_failed":
                    _mark_claim_failed(db, claim.id, outcome)
                else:
                    result = value
                    if result is None:
                        claim.status = "extracted"
                    else:
                        _persist_ranked_evidence(db, claim.id, result.evidence)
                        if result.unavailable:
                            claim.status = "failed"
                        elif result.evidence:
                            claim.status = "retrieved"
                        else:
                            claim.status = "no_evidence"
                    db.commit()
                next_persist_index += 1

        with ThreadPoolExecutor(
            max_workers=pool_size,
            thread_name_prefix="verifai-claim-retrieval",
        ) as executor:
            while (
                futures
                or next_claim_index < len(claims_to_retrieve)
            ):
                while (
                    next_claim_index < len(claims_to_retrieve)
                    and len(futures) < pool_size
                    and time.monotonic() < deadline
                ):
                    claim = claims_to_retrieve[next_claim_index]
                    claim.status = "retrieving"
                    db.commit()
                    future = executor.submit(
                        _retrieve_claim_before_deadline,
                        claim.claim_text,
                        subject,
                        search_fns,
                        embed_fn,
                        enrich_fn,
                        deadline,
                        semantic_scholar_circuit,
                    )
                    futures[future] = next_claim_index
                    next_claim_index += 1

                if not futures:
                    break

                completed, _ = wait(
                    futures,
                    return_when=FIRST_COMPLETED,
                )
                for future in sorted(completed, key=futures.__getitem__):
                    claim_index = futures.pop(future)
                    try:
                        result = future.result()
                    except EmbeddingUnavailableError:
                        outcomes[claim_index] = (
                            "embedding_unavailable",
                            None,
                        )
                    except Exception:
                        outcomes[claim_index] = ("retrieval_failed", None)
                    else:
                        outcomes[claim_index] = (
                            "deferred" if result is None else "result",
                            result,
                        )
                persist_ready_outcomes()


def process_session(
    session_id: str, search_external_sources: bool = False
) -> None:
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

        session_data = db.execute(
            select(
                VerificationSession.original_text,
                VerificationSession.subject,
            ).where(
                VerificationSession.id == session_id
            )
        ).one_or_none()
        if session_data is None:
            db.rollback()
            return
        original_text, subject = session_data
        db.commit()

        extracted_claims = extract_claims(original_text)
        claims = [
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
        ]
        db.add_all(claims)
        db.commit()

        if search_external_sources:
            try:
                _retrieve_claims(db, session_id, subject)
            except Exception:
                db.rollback()
                db.execute(
                    update(Claim)
                    .where(
                        Claim.session_id == session_id,
                        Claim.status == "retrieving",
                    )
                    .values(status="failed")
                )
                db.commit()
                logger.warning("Claim retrieval stage failed: code=retrieval_failed")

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
