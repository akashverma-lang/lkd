"""initial tables: posts, query_logs, rate_limits

Revision ID: 0001
Revises:
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "posts",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("keyword", sa.String(256), nullable=False, index=True),
        sa.Column("author", sa.String(256), nullable=False, server_default=""),
        sa.Column("headline", sa.String(512), nullable=True),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("posted_at", sa.DateTime(), nullable=True),
        sa.Column("posted_at_raw", sa.String(64), nullable=True),
        sa.Column("reactions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("url", sa.String(1024), nullable=False, server_default=""),
        sa.Column("source", sa.String(16), nullable=False, server_default="linkedin"),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "query_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("keyword", sa.String(256), nullable=False),
        sa.Column("filters", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("tier_used", sa.String(32), nullable=False, server_default="cache"),
        sa.Column("result_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "rate_limits",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("searches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("posts", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("rate_limits")
    op.drop_table("query_logs")
    op.drop_table("posts")
