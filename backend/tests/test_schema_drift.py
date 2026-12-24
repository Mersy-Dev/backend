import json

import pytest
from sqlalchemy import create_engine, inspect, text

from app.models import EvidenceSource
from scripts import add_missing_columns
from scripts.add_missing_columns import apply_missing_columns


def _create_legacy_evidence_table(database_path):
    engine = create_engine(f"sqlite:///{database_path}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE evidence_sources ("
            "id VARCHAR(36) PRIMARY KEY, title_only BOOLEAN, flags JSON)"
        )
        connection.execute(
            text(
                "INSERT INTO evidence_sources (id, title_only, flags) "
                "VALUES (:id, :title_only, :flags)"
            ),
            [
                {
                    "id": "legacy-title-flag",
                    "title_only": False,
                    "flags": json.dumps(["title_only"]),
                },
                {
                    "id": "legacy-title-column",
                    "title_only": True,
                    "flags": json.dumps([]),
                },
                {
                    "id": "legacy-abstract",
                    "title_only": False,
                    "flags": json.dumps([]),
                },
            ],
        )
    return engine


def test_deprecated_stopgap_adds_nullable_columns_and_backfills(tmp_path):
    database_path = tmp_path / "legacy.db"
    backup_path = tmp_path / "legacy.db.bak"
    engine = _create_legacy_evidence_table(database_path)
    try:
        missing = apply_missing_columns(
            engine,
            yes=False,
            backup_path=backup_path,
        )
        assert missing == {
            "evidence_sources": [
                column.name
                for column in EvidenceSource.__table__.columns
                if column.name not in {"id", "title_only", "flags"}
            ]
        }
        assert not backup_path.exists()

        apply_missing_columns(
            engine,
            yes=True,
            backup_path=backup_path,
        )
        assert backup_path.is_file()
        columns = {
            column["name"]: column
            for column in inspect(engine).get_columns("evidence_sources")
        }
        assert columns["passage_origin"]["nullable"] is True
        assert columns["passage_section_name"]["nullable"] is True
        with engine.connect() as connection:
            origins = dict(
                connection.execute(
                    text(
                        "SELECT id, passage_origin FROM evidence_sources"
                    )
                ).all()
            )
        assert origins == {
            "legacy-title-flag": "title",
            "legacy-title-column": "title",
            "legacy-abstract": "abstract",
        }

        backup_before = backup_path.read_bytes()
        assert apply_missing_columns(
            engine,
            yes=True,
            backup_path=backup_path,
        ) == {}
        assert backup_path.read_bytes() == backup_before
    finally:
        engine.dispose()


def test_deprecated_stopgap_refuses_non_sqlite(monkeypatch):
    class NonSQLiteEngine:
        dialect = type("Dialect", (), {"name": "postgresql"})()

    monkeypatch.setattr(add_missing_columns, "engine", NonSQLiteEngine())
    with pytest.raises(SystemExit, match="SQLite only"):
        add_missing_columns.main(["--yes"])
