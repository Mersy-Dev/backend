import pytest
from sqlalchemy import create_engine, func, inspect, select

from app.db import Base
from app.models import EvidenceSource
from scripts import reset_evidence_table


def test_reset_recreates_empty_evidence_table_and_refuses_nonempty(
    monkeypatch, capsys
):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(reset_evidence_table, "engine", engine)
    Base.metadata.create_all(bind=engine)
    EvidenceSource.__table__.drop(engine)

    reset_evidence_table.main()
    output = capsys.readouterr().out
    columns = {
        column["name"]
        for column in inspect(engine).get_columns("evidence_sources")
    }
    assert "evidence_sources was empty" in output
    assert "embedding_score" in columns
    assert "rank" in columns

    with engine.begin() as connection:
        connection.execute(
            EvidenceSource.__table__.insert().values(
                claim_id="synthetic-claim",
                source_api="crossref",
                external_id="synthetic:row",
                title="Synthetic evidence row",
                authors=[],
            )
        )
    with pytest.raises(SystemExit, match="must never be used"):
        reset_evidence_table.main()
    with engine.connect() as connection:
        assert connection.scalar(
            select(func.count()).select_from(EvidenceSource.__table__)
        ) == 1
    engine.dispose()
