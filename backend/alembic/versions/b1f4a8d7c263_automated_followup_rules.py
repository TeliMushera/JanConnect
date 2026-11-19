"""Add automated unopened-message follow-up rules."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b1f4a8d7c263"
down_revision: Union[str, Sequence[str], None] = "9c4e7b1a2f6d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("automated", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "ix_messages_automation_due",
        "messages",
        ["campaign_id", "channel", "status", "sent_at", "automated"],
    )
    op.create_table(
        "automation_rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("source_channel", sa.String(length=30), nullable=False),
        sa.Column("fallback_channel", sa.String(length=30), nullable=False),
        sa.Column("unopened_hours", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaigns.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_automation_rules_campaign_id", "automation_rules", ["campaign_id"]
    )
    op.create_table(
        "automation_executions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=False),
        sa.Column("source_message_id", sa.Integer(), nullable=False),
        sa.Column("followup_message_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["rule_id"], ["automation_rules.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["source_message_id"], ["messages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["followup_message_id"], ["messages.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "rule_id", "source_message_id",
            name="uq_automation_rule_source_message",
        ),
    )


def downgrade() -> None:
    op.drop_table("automation_executions")
    op.drop_index("ix_automation_rules_campaign_id", table_name="automation_rules")
    op.drop_table("automation_rules")
    op.drop_index("ix_messages_automation_due", table_name="messages")
    op.drop_column("messages", "automated")
