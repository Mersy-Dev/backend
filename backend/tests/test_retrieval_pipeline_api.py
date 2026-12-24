import threading
import time
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import SessionLocal
from app.ml.embedding_model import EmbeddingUnavailableError
from app.models import Claim, EvidenceSource, User, VerificationSession
from app.routers import verification
from app.services import pipeline
from app.services.evidence_retrieval import RankedEvidence, RetrievalResult
from app.services.passages import Passage, SourceReference
from app.services.sources.base import SourceRecord


@pytest.fixture(autouse=True)
def disable_real_embedding_warmup(monkeypatch):
    monkeypatch.setattr(pipeline, "warm_up_embedding_model", lambda: None)


def _ranked_evidence(claim_id_placeholder="unused"):
    record = SourceRecord(
        source_api="crossref",
        external_id="synthetic:1",
        title="Synthetic evidence record",
        authors=["Ayo Researcher"],
        venue="Synthetic Journal",
        year=2024,
        doi="10.1234/synthetic",
        url="https://example.test/synthetic",
        abstract="Synthetic evidence describes the reported study outcomes.",
        cited_by_count=4,
        is_retracted=False,
        work_type="journal-article",
        also_found_in=["openalex"],
    )
    passage = Passage(
        text="Synthetic evidence describes the reported study outcomes.",
        source_ref=SourceReference(
            external_id=record.external_id,
            source_api=record.source_api,
        ),
        sentence_start=0,
        title_only=False,
    )
    return RankedEvidence(
        record=record,
        passage=passage,
        relevance=0.82,
        embedding_score=0.9,
        lexical_score=0.63,
        credibility_score=0.84,
        credibility_reason="Synthetic journal article with a DOI.",
        flags=[],
        matches_cited_hint=False,
        rank=1,
    )


def _result_with_evidence():
    return RetrievalResult(
        evidence=[_ranked_evidence()],
        sources_queried=["crossref", "openalex"],
        sources_failed={},
        unavailable=False,
    )


def test_external_search_false_keeps_claim_extracted_and_makes_no_retrieval_calls(
    client, auth_headers, monkeypatch
):
    def unexpected_call():
        raise AssertionError("Retrieval dependencies must not be created")

    monkeypatch.setattr(pipeline, "create_default_retrieval_dependencies", unexpected_call)
    response = client.post(
        "/api/verification/submit",
        json={"text": "Researchers measured outcomes in 2024."},
        headers=auth_headers,
    )

    assert response.status_code == 201
    claims = client.get(
        f"/api/verification/{response.json()['id']}/claims",
        headers=auth_headers,
    ).json()
    assert claims and all(claim["status"] == "extracted" for claim in claims)


def test_external_search_true_persists_evidence_and_completes_session(
    client, auth_headers, monkeypatch
):
    calls = []
    warmups = []
    monkeypatch.setattr(
        pipeline,
        "warm_up_embedding_model",
        lambda: warmups.append(True),
    )
    monkeypatch.setattr(
        pipeline,
        "create_default_retrieval_dependencies",
        lambda: ({}, lambda texts: None, lambda dois: []),
    )

    def retrieve(claim_text, subject, **kwargs):
        calls.append((claim_text, subject, kwargs["time_budget_seconds"]))
        return _result_with_evidence()

    monkeypatch.setattr(pipeline, "retrieve_for_claim", retrieve)
    response = client.post(
        "/api/verification/submit",
        json={
            "text": "Researchers measured outcomes in 2024.",
            "subject": "Public Health",
            "search_external_sources": True,
        },
        headers=auth_headers,
    )
    session_id = response.json()["id"]
    claims = client.get(
        f"/api/verification/{session_id}/claims", headers=auth_headers
    ).json()
    evidence = client.get(
        f"/api/verification/{session_id}/evidence", headers=auth_headers
    ).json()
    session = client.get(
        f"/api/verification/{session_id}", headers=auth_headers
    ).json()

    assert session["status"] == "completed"
    assert claims[0]["status"] == "retrieved"
    assert evidence[0]["claim_status"] == "retrieved"
    stored = evidence[0]["evidence"][0]
    assert stored["title"] == "Synthetic evidence record"
    assert stored["relevance_score"] == 0.82
    assert stored["embedding_score"] == 0.9
    assert stored["also_found_in"] == ["openalex"]
    assert calls and calls[0][1] == "Public Health"
    assert warmups == [True]


def test_max_claim_retrieval_leaves_extra_claims_extracted(
    client, auth_headers, monkeypatch
):
    monkeypatch.setattr(pipeline.settings, "max_claims_retrieval", 1)
    monkeypatch.setattr(
        pipeline,
        "create_default_retrieval_dependencies",
        lambda: ({}, lambda texts: None, lambda dois: []),
    )
    calls = []
    monkeypatch.setattr(
        pipeline,
        "retrieve_for_claim",
        lambda *_args, **_kwargs: calls.append(True)
        or RetrievalResult([], ["crossref"], {}, False),
    )
    response = client.post(
        "/api/verification/submit",
        json={
            "text": (
                "Researchers measured outcomes in 2024. "
                "The trial enrolled 250 participants."
            ),
            "search_external_sources": True,
        },
        headers=auth_headers,
    )
    claims = client.get(
        f"/api/verification/{response.json()['id']}/claims",
        headers=auth_headers,
    ).json()

    assert len(calls) == 1
    assert [claim["status"] for claim in claims] == ["no_evidence", "extracted"]


def test_session_time_budget_stops_retrieval_of_later_claims(
    client, auth_headers, monkeypatch
):
    monkeypatch.setattr(pipeline.settings, "max_claims_retrieval", 10)
    monkeypatch.setattr(pipeline.settings, "retrieval_session_budget_seconds", 0.02)
    monkeypatch.setattr(pipeline, "warm_up_embedding_model", lambda: None)
    fake_clock = [0.0]
    monkeypatch.setattr(
        pipeline,
        "time",
        SimpleNamespace(
            monotonic=lambda: fake_clock[0],
            perf_counter=time.perf_counter,
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "create_default_retrieval_dependencies",
        lambda: ({}, lambda texts: None, lambda dois: []),
    )
    calls = []

    def slow_retrieve(*_args, **kwargs):
        calls.append(kwargs["time_budget_seconds"])
        fake_clock[0] += 0.03
        return RetrievalResult([], ["crossref"], {}, False)

    monkeypatch.setattr(pipeline, "retrieve_for_claim", slow_retrieve)
    response = client.post(
        "/api/verification/submit",
        json={
            "text": (
                "Researchers measured outcomes in 2024. "
                "The trial enrolled 250 participants."
            ),
            "search_external_sources": True,
        },
        headers=auth_headers,
    )
    claims = client.get(
        f"/api/verification/{response.json()['id']}/claims",
        headers=auth_headers,
    ).json()

    assert 1 <= len(calls) <= 2
    assert all(0 < budget <= 0.02 for budget in calls)
    assert [claim["status"] for claim in claims] == [
        "no_evidence" if index < len(calls) else "extracted"
        for index in range(2)
    ]


def test_claim_retrieval_is_bounded_and_persists_results_in_claim_order(
    client, auth_headers, monkeypatch
):
    monkeypatch.setattr(pipeline.settings, "max_claims_retrieval", 8)
    monkeypatch.setattr(
        pipeline,
        "create_default_retrieval_dependencies",
        lambda: ({}, lambda texts: None, lambda dois: []),
    )
    active = 0
    max_active = 0
    lock = threading.Lock()
    first_wave = threading.Barrier(3)
    titles_by_claim = {}

    def retrieve(claim_text, _subject, **_kwargs):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        try:
            if len(titles_by_claim) < 3:
                first_wave.wait(timeout=5)
            time.sleep(0.03)
            title = f"Evidence for {claim_text}"
            titles_by_claim[claim_text] = title
            result = _result_with_evidence()
            item = result.evidence[0]
            return replace(
                result,
                evidence=[
                    replace(
                        item,
                        record=replace(item.record, title=title),
                    )
                ],
            )
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(pipeline, "retrieve_for_claim", retrieve)
    response = client.post(
        "/api/verification/submit",
        json={
            "text": (
                "Researchers measured outcomes in 2024. "
                "The trial enrolled 250 participants. "
                "Researchers surveyed 120 families in 2022. "
                "The program reached 40 communities in 2023."
            ),
            "search_external_sources": True,
        },
        headers=auth_headers,
    )
    session_id = response.json()["id"]
    claims = client.get(
        f"/api/verification/{session_id}/claims", headers=auth_headers
    ).json()
    evidence_groups = client.get(
        f"/api/verification/{session_id}/evidence", headers=auth_headers
    ).json()

    assert max_active == 3
    checkworthy_claims = [
        claim["claim_text"] for claim in claims if claim["is_checkworthy"]
    ]
    assert len(checkworthy_claims) == 4
    assert [group["evidence"][0]["title"] for group in evidence_groups] == [
        titles_by_claim[claim_text] for claim_text in checkworthy_claims
    ]


def test_embedding_failure_marks_only_its_claim_failed(
    client, auth_headers, monkeypatch
):
    monkeypatch.setattr(pipeline.settings, "max_claims_retrieval", 10)
    monkeypatch.setattr(
        pipeline,
        "create_default_retrieval_dependencies",
        lambda: ({}, lambda texts: None, lambda dois: []),
    )
    calls = []

    def fail_first(*_args, **_kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise EmbeddingUnavailableError("safe error")
        return RetrievalResult([], ["crossref"], {}, False)

    monkeypatch.setattr(pipeline, "retrieve_for_claim", fail_first)
    response = client.post(
        "/api/verification/submit",
        json={
            "text": (
                "Researchers measured outcomes in 2024. "
                "The trial enrolled 250 participants."
            ),
            "search_external_sources": True,
        },
        headers=auth_headers,
    )
    claims = client.get(
        f"/api/verification/{response.json()['id']}/claims",
        headers=auth_headers,
    ).json()

    assert len(calls) == 2
    assert [claim["status"] for claim in claims] == ["failed", "no_evidence"]


def test_search_submission_cap_returns_429_without_creating_session(
    client, auth_headers, monkeypatch
):
    monkeypatch.setattr(verification, "process_session", lambda *_args: None)
    payload = {
        "text": "Researchers measured outcomes in 2024.",
        "search_external_sources": True,
    }
    for _ in range(10):
        assert client.post(
            "/api/verification/submit", json=payload, headers=auth_headers
        ).status_code == 201

    before = len(client.get("/api/verification/history", headers=auth_headers).json())
    limited = client.post(
        "/api/verification/submit", json=payload, headers=auth_headers
    )
    after = len(client.get("/api/verification/history", headers=auth_headers).json())

    assert limited.status_code == 429
    assert "10 submissions per 24 hours" in limited.json()["detail"]
    assert before == after == 10


def test_evidence_endpoint_requires_auth_ownership_and_orders_results(
    client, auth_headers, make_user
):
    session_id = client.post(
        "/api/verification/submit",
        json={"text": "Researchers measured outcomes in 2024."},
        headers=auth_headers,
    ).json()["id"]
    with SessionLocal() as db:
        claim = db.scalar(select(Claim).where(Claim.session_id == session_id))
        claim.status = "retrieved"
        for rank in (2, 1):
            db.add(
                EvidenceSource(
                    claim_id=claim.id,
                    source_api="crossref",
                    external_id=f"synthetic:{rank}",
                    title=f"Synthetic evidence {rank}",
                    authors=["Synthetic Author"],
                    passage_text="Synthetic plain evidence text.",
                    rank=rank,
                )
            )
        db.commit()

    path = f"/api/verification/{session_id}/evidence"
    assert client.get(path).status_code == 401
    other_user = make_user("other-evidence@example.com")
    assert client.get(path, headers=other_user).status_code == 404
    response = client.get(path, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()[0]["claim_status"] == "retrieved"
    assert [item["rank"] for item in response.json()[0]["evidence"]] == [1, 2]
    assert client.get("/api/verification/history", headers=auth_headers).status_code == 200


def test_evidence_cascades_on_session_claim_and_account_deletion(
    client, auth_headers, make_user
):
    session_id = client.post(
        "/api/verification/submit",
        json={"text": "Researchers measured outcomes in 2024."},
        headers=auth_headers,
    ).json()["id"]
    with SessionLocal() as db:
        claim = db.scalar(select(Claim).where(Claim.session_id == session_id))
        db.add(
            EvidenceSource(
                claim_id=claim.id,
                source_api="crossref",
                external_id="synthetic:session",
                title="Synthetic session evidence",
                authors=[],
                rank=1,
            )
        )
        db.commit()
    assert client.delete(
        f"/api/verification/{session_id}", headers=auth_headers
    ).status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(EvidenceSource)) == 0

    account_headers = make_user("evidence-delete@example.com")
    account_id = client.get("/api/auth/me", headers=account_headers).json()["id"]
    account_session = VerificationSession(
        user_id=account_id,
        original_text="The study enrolled 250 participants.",
        status="completed",
    )
    with SessionLocal() as db:
        db.add(account_session)
        db.flush()
        claim = Claim(
            session_id=account_session.id,
            claim_text="The study enrolled 250 participants.",
            source_sentence="The study enrolled 250 participants.",
            position=0,
            is_checkworthy=True,
        )
        db.add(claim)
        db.flush()
        db.add(
            EvidenceSource(
                claim_id=claim.id,
                source_api="crossref",
                external_id="synthetic:account",
                title="Synthetic account evidence",
                authors=[],
                rank=1,
            )
        )
        db.commit()
        claim_id = claim.id

    with SessionLocal() as db:
        db.delete(db.get(Claim, claim_id))
        db.commit()
        assert db.scalar(select(func.count()).select_from(EvidenceSource)) == 0

    with SessionLocal() as db:
        remaining_claim = Claim(
            session_id=account_session.id,
            claim_text="The study enrolled 251 participants.",
            source_sentence="The study enrolled 251 participants.",
            position=1,
            is_checkworthy=True,
        )
        db.add(remaining_claim)
        db.flush()
        db.add(
            EvidenceSource(
                claim_id=remaining_claim.id,
                source_api="crossref",
                external_id="synthetic:account-cascade",
                title="Synthetic account cascade evidence",
                authors=[],
                rank=1,
            )
        )
        db.commit()
    assert client.delete("/api/auth/me", headers=account_headers).status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(EvidenceSource)) == 0
