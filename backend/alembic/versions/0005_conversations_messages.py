"""Create conversations and messages; link hand-off tickets to their conversation.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = ("user", "assistant")  # frozen copy, see 0004


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            f"role IN ({', '.join(repr(r) for r in ROLES)})", name="ck_messages_role"
        ),
    )
    op.create_index("ix_messages_conversation_id_id", "messages", ["conversation_id", "id"])
    op.add_column("handoff_tickets", sa.Column("conversation_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "handoff_tickets_conversation_id_fkey",
        "handoff_tickets",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("handoff_tickets_conversation_id_fkey", "handoff_tickets")
    op.drop_column("handoff_tickets", "conversation_id")
    op.drop_index("ix_messages_conversation_id_id", "messages")
    op.drop_table("messages")
    op.drop_table("conversations")
