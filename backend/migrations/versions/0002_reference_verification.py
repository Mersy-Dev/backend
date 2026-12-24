"""Add reference verification and citation marker tables.

Revision ID: 0002_reference_verification
Revises: 0001_baseline
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_reference_verification"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("verification_sessions") as batch_op:
        batch_op.add_column(
            sa.Column(
                "check_references",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(
            sa.Column(
                "references_status",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'not_requested'"),
            )
        )

    op.create_table(
        "claim_citations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("claim_id", sa.String(length=36), nullable=False),
        sa.Column("raw_marker", sa.String(length=600), nullable=False),
        sa.Column("authors", sa.JSON(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["claim_id"], ["claims.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_claim_citations_claim_id",
        "claim_citations",
        ["claim_id"],
        unique=False,
    )

    op.create_table(
        "academic_references",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("parsed_authors", sa.JSON(), nullable=False),
        sa.Column("parsed_title", sa.String(length=600), nullable=True),
        sa.Column("parsed_venue", sa.String(length=600), nullable=True),
        sa.Column("parsed_year", sa.Integer(), nullable=True),
        sa.Column("parsed_doi", sa.String(length=255), nullable=True),
        sa.Column("parse_quality", sa.String(length=20), nullable=False),
        sa.Column("match_status", sa.String(length=20), nullable=True),
        sa.Column("matched_record", sa.JSON(), nullable=True),
        sa.Column("field_checks", sa.JSON(), nullable=False),
        sa.Column("flags", sa.JSON(), nullable=False),
        sa.Column("in_text_markers", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["verification_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "session_id",
            "position",
            name="uq_academic_references_session_position",
        ),
    )
    op.create_index(
        "ix_academic_references_session_id",
        "academic_references",
        ["session_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_academic_references_session_id",
        table_name="academic_references",
    )
    op.drop_table("academic_references")
    op.drop_index(
        "ix_claim_citations_claim_id",
        table_name="claim_citations",
    )
    op.drop_table("claim_citations")
    with op.batch_alter_table("verification_sessions") as batch_op:
        batch_op.drop_column("references_status")
        batch_op.drop_column("check_references")
