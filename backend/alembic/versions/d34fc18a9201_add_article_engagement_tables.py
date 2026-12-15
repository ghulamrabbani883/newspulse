"""add article read and bookmark tables

Revision ID: d34fc18a9201
Revises: a59e220ebbd5
Create Date: 2026-12-15 10:34:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d34fc18a9201"
down_revision: str | Sequence[str] | None = "a59e220ebbd5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_article_reads",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=False),
        sa.Column(
            "first_read_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_read_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "article_id"),
    )
    op.create_index(
        "ix_user_article_reads_user_last_read_at",
        "user_article_reads",
        ["user_id", "last_read_at"],
    )
    op.create_table(
        "user_article_bookmarks",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "article_id"),
    )
    op.create_index(
        "ix_user_article_bookmarks_user_created_at",
        "user_article_bookmarks",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_user_article_bookmarks_user_created_at",
        table_name="user_article_bookmarks",
    )
    op.drop_table("user_article_bookmarks")
    op.drop_index(
        "ix_user_article_reads_user_last_read_at",
        table_name="user_article_reads",
    )
    op.drop_table("user_article_reads")
