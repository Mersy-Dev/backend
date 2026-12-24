"""Deprecated development-only schema stopgap; use Alembic migrations."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from sqlalchemy import Engine, inspect, text

from app.db import Base, engine
from app.models import EvidenceSource


def _missing_columns(bind: Engine) -> dict[str, list[str]]:
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    missing: dict[str, list[str]] = {}
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        existing = {
            column["name"] for column in inspector.get_columns(table.name)
        }
        absent = [
            column.name
            for column in table.columns
            if column.name not in existing
        ]
        if absent:
            missing[table.name] = absent
    return missing


def _sqlite_file(bind: Engine) -> Path:
    if bind.dialect.name != "sqlite":
        raise SystemExit("This development-only script supports SQLite only.")
    database = bind.url.database
    if not database or database == ":memory:":
        raise SystemExit("A file-backed SQLite database is required.")
    path = Path(database).resolve()
    if not path.is_file():
        raise SystemExit("The SQLite database file does not exist.")
    return path


def _backfill_passage_origin(bind: Engine) -> int:
    columns = {
        column["name"]
        for column in inspect(bind).get_columns(EvidenceSource.__tablename__)
    }
    if not {"passage_origin", "title_only"}.issubset(columns):
        return 0
    flags_expression = "flags" if "flags" in columns else "NULL"
    table_name = bind.dialect.identifier_preparer.quote(
        EvidenceSource.__tablename__
    )
    with bind.begin() as connection:
        rows = connection.execute(
            text(
                f"SELECT rowid, passage_origin, title_only, {flags_expression} "
                f"FROM {table_name}"
            )
        ).all()
        updated = 0
        for rowid, origin, title_only, flags in rows:
            if origin not in (None, ""):
                continue
            if isinstance(flags, str):
                try:
                    flags = json.loads(flags)
                except json.JSONDecodeError:
                    flags = []
            flag_values = flags if isinstance(flags, list) else []
            is_title = bool(title_only) or "title_only" in flag_values
            connection.execute(
                text(
                    f"UPDATE {table_name} SET passage_origin = :origin "
                    "WHERE rowid = :rowid AND "
                    "(passage_origin IS NULL OR passage_origin = '')"
                ),
                {
                    "origin": "title" if is_title else "abstract",
                    "rowid": rowid,
                },
            )
            updated += 1
    return updated


def apply_missing_columns(
    bind: Engine,
    *,
    yes: bool,
    backup_path: Path | None = None,
) -> dict[str, list[str]]:
    missing = _missing_columns(bind)
    if not missing or not yes:
        return missing

    database_path = _sqlite_file(bind)
    resolved_backup = backup_path or database_path.with_suffix(
        database_path.suffix + ".bak"
    )
    if resolved_backup.exists():
        raise SystemExit(
            "Refusing to overwrite an existing backup; preserve or move it "
            "before retrying."
        )
    shutil.copy2(database_path, resolved_backup)

    with bind.begin() as connection:
        for table_name, column_names in sorted(missing.items()):
            table = Base.metadata.tables[table_name]
            quoted_table = bind.dialect.identifier_preparer.quote(table_name)
            for column_name in column_names:
                column = table.columns[column_name]
                quoted_column = bind.dialect.identifier_preparer.quote(
                    column_name
                )
                sql_type = column.type.compile(dialect=bind.dialect)
                connection.exec_driver_sql(
                    f"ALTER TABLE {quoted_table} ADD COLUMN "
                    f"{quoted_column} {sql_type}"
                )

    backfilled = _backfill_passage_origin(bind)
    print(f"Backup created at: {resolved_backup}")
    for table_name, column_names in sorted(missing.items()):
        print(
            f"Added nullable columns to {table_name}: "
            f"{', '.join(column_names)}"
        )
    if backfilled:
        print(
            f"Backfilled passage_origin for {backfilled} row(s) using "
            "title_only/flags."
        )
    return missing


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Dev-only SQLite schema stopgap. Lists missing model columns; "
            "--yes backs up the database before adding nullable columns."
        )
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Create a .bak copy, then add missing nullable columns.",
    )
    args = parser.parse_args(argv)
    if engine.dialect.name != "sqlite":
        raise SystemExit("This development-only script supports SQLite only.")
    missing = apply_missing_columns(engine, yes=args.yes)
    if not missing:
        print("Schema is current; no changes made.")
    elif not args.yes:
        for table_name, column_names in sorted(missing.items()):
            print(f"Missing columns in {table_name}: {', '.join(column_names)}")
        print("Re-run with --yes to back up and add the columns.")


if __name__ == "__main__":
    main()
