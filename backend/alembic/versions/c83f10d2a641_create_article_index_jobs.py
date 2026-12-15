"""create article indexing job status

Revision ID: c83f10d2a641
Revises: d34fc18a9201
Create Date: 2026-12-15 12:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c83f10d2a641"
down_revision: Union[str, Sequence[str], None] = "d34fc18a9201"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "article_index_jobs",
        sa.Column("task_id", sa.String(length=255), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="queued",
            nullable=False,
        ),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')",
            name="ck_article_index_jobs_status",
        ),
        sa.PrimaryKeyConstraint("task_id"),
    )
    op.create_index(
        "ix_article_index_jobs_article_id",
        "article_index_jobs",
        ["article_id"],
        unique=False,
    )
    op.create_index(
        "ix_article_index_jobs_article_created_at",
        "article_index_jobs",
        ["article_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_article_index_jobs_article_created_at",
        table_name="article_index_jobs",
    )
    op.drop_index("ix_article_index_jobs_article_id", table_name="article_index_jobs")
    op.drop_table("article_index_jobs")
