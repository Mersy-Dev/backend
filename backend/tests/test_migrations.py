from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text

from app import models as _models
from app.config import settings
from app.db import Base, assert_database_at_head

_ALEMBIC_CONFIG_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def _config() -> Config:
    return Config(str(_ALEMBIC_CONFIG_PATH))


def _database(tmp_path, monkeypatch, name: str):
    url = f"sqlite:///{(tmp_path / name).as_posix()}"
    monkeypatch.setattr(settings, "database_url", url)
    return create_engine(url)


def _assert_schema_matches_models(engine):
    with engine.connect() as connection:
        migration_context = MigrationContext.configure(
            connection,
            opts={"compare_type": True},
        )
        assert compare_metadata(migration_context, Base.metadata) == []


def test_upgrade_head_creates_complete_model_schema(tmp_path, monkeypatch):
    engine = _database(tmp_path, monkeypatch, "upgrade.db")
    try:
        command.upgrade(_config(), "head")
        assert_database_at_head(engine)
        _assert_schema_matches_models(engine)
    finally:
        engine.dispose()


def test_upgrade_from_0001_to_0002(tmp_path, monkeypatch):
    engine = _database(tmp_path, monkeypatch, "upgrade-0001-0002.db")
    try:
        command.upgrade(_config(), "0001_baseline")
        command.upgrade(_config(), "0002_reference_verification")
        with engine.connect() as connection:
            inspector = __import__("sqlalchemy").inspect(engine)
            assert "academic_references" in inspector.get_table_names()
            assert "claim_citations" in inspector.get_table_names()
            session_columns = {
                column["name"] for column in inspector.get_columns("verification_sessions")
            }
            assert {"check_references", "references_status"} <= session_columns
        command.downgrade(_config(), "0001_baseline")
        with engine.connect() as connection:
            inspector = __import__("sqlalchemy").inspect(engine)
            assert "academic_references" not in inspector.get_table_names()
            assert "claim_citations" not in inspector.get_table_names()
    finally:
        engine.dispose()


def test_downgrade_base_then_upgrade_head(tmp_path, monkeypatch):
    engine = _database(tmp_path, monkeypatch, "roundtrip.db")
    try:
        command.upgrade(_config(), "head")
        command.downgrade(_config(), "base")
        with engine.connect() as connection:
            assert not inspect_table_names(connection)

        command.upgrade(_config(), "head")
        assert_database_at_head(engine)
        _assert_schema_matches_models(engine)
    finally:
        engine.dispose()


def test_startup_check_refuses_unversioned_and_outdated_databases(
    tmp_path, monkeypatch
):
    engine = _database(tmp_path, monkeypatch, "unversioned.db")
    try:
        Base.metadata.create_all(engine)
        with pytest.raises(RuntimeError, match="unversioned"):
            assert_database_at_head(engine)

        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE alembic_version ("
                "version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
            )
            connection.execute(
                text("INSERT INTO alembic_version (version_num) VALUES (:rev)"),
                {"rev": "0000_old_revision"},
            )
        with pytest.raises(RuntimeError, match="out of date"):
            assert_database_at_head(engine)
    finally:
        engine.dispose()


def test_existing_current_schema_can_be_stamped(tmp_path, monkeypatch):
    engine = _database(tmp_path, monkeypatch, "current.db")
    try:
        Base.metadata.create_all(engine)
        command.stamp(_config(), "head")
        assert_database_at_head(engine)
        _assert_schema_matches_models(engine)
    finally:
        engine.dispose()


def inspect_table_names(connection) -> set[str]:
    return set(
        connection.execute(
            text(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name != 'alembic_version'"
            )
        ).scalars()
    )
