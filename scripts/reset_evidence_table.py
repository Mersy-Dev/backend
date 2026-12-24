"""Deprecated development-only stopgap; use Alembic migrations instead."""

from __future__ import annotations

from sqlalchemy import func, inspect, select

from app.db import Base, engine
from app.models import EvidenceSource


def main() -> None:
    row_count = 0
    if inspect(engine).has_table(EvidenceSource.__tablename__):
        with engine.connect() as connection:
            row_count = connection.scalar(
                select(func.count()).select_from(EvidenceSource.__table__)
            ) or 0
    if row_count:
        raise SystemExit(
            "Refusing to reset evidence_sources: the table contains "
            f"{row_count} row(s). This dev-only script must never be used "
            "once real data exists."
        )

    EvidenceSource.__table__.drop(engine, checkfirst=True)
    Base.metadata.create_all(bind=engine)
    columns = [
        column["name"]
        for column in inspect(engine).get_columns(EvidenceSource.__tablename__)
    ]
    print("evidence_sources was empty; dropped and recreated the table.")
    print("Columns: " + ", ".join(columns))


if __name__ == "__main__":
    main()
