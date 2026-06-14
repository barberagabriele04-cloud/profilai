"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-05-16

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_active", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "interview_sessions",
        sa.Column("session_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(500), nullable=True),
        sa.Column("current_block", sa.Integer, nullable=False, server_default="1"),
        sa.Column("current_section", sa.String(10), nullable=True),
        sa.Column("blocks_completed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("profile_registry_encrypted", sa.LargeBinary, nullable=False),
        sa.Column("conversation_log", sa.JSON, nullable=False),
        sa.Column("conversation_summary", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_interview_sessions_user_id", "interview_sessions", ["user_id"])

    op.create_table(
        "profile_versions",
        sa.Column("version_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(10), nullable=False),
        sa.Column("skill_md_path", sa.String(500), nullable=False),
        sa.Column("profile_json_encrypted", sa.LargeBinary, nullable=False),
        sa.Column("blocks_completed", sa.Integer, nullable=False),
        sa.Column("interview_quality", sa.String(10), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0.0"),
    )
    op.create_index("ix_profile_versions_user_id", "profile_versions", ["user_id"])

    op.create_table(
        "api_call_log",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("session_id", sa.String(36), nullable=True),
        sa.Column("purpose", sa.String(50), nullable=False),
        sa.Column("model", sa.String(60), nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cache_read_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cache_write_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("duration_ms", sa.Integer, nullable=True),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_api_call_log_user_id", "api_call_log", ["user_id"])
    op.create_index("ix_api_call_log_session_id", "api_call_log", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_api_call_log_session_id", "api_call_log")
    op.drop_index("ix_api_call_log_user_id", "api_call_log")
    op.drop_table("api_call_log")
    op.drop_index("ix_profile_versions_user_id", "profile_versions")
    op.drop_table("profile_versions")
    op.drop_index("ix_interview_sessions_user_id", "interview_sessions")
    op.drop_table("interview_sessions")
    op.drop_table("users")
