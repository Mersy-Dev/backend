from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def assert_database_at_head(bind: Engine = engine) -> None:
    config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    config = Config(str(config_path))
    head = ScriptDirectory.from_config(config).get_current_head()
    if head is None:
        raise RuntimeError("Alembic has no migration head configured.")

    with bind.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    if current == head:
        return

    state = "unversioned" if current is None else "out of date"
    raise RuntimeError(
        f"Database migration revision is {state}; the application requires "
        "the Alembic head. From the backend directory, run "
        "`alembic upgrade head` for a new database. For an existing database "
        "whose schema is already current, back it up first, then run "
        "`alembic stamp head`."
    )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
