"""Add delivery columns to messages and the channel_settings table."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7d3f1c92b64"
down_revision: Union[str, Sequence[str], None] = "c4a2d6931f10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("audience_member_id", sa.Integer(), nullable=True))
    op.add_column("messages", sa.Column("campaign_content_id", sa.Integer(), nullable=True))
    op.add_column(
        "messages",
        sa.Column("channel", sa.String(length=30), nullable=False, server_default="SMS"),
    )
    op.add_column("messages", sa.Column("recipient", sa.String(length=150), nullable=True))
    op.add_column("messages", sa.Column("provider_message_id", sa.String(length=150), nullable=True))
    op.add_column("messages", sa.Column("tracking_id", sa.String(length=36), nullable=True))
    op.add_column("messages", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column(
        "messages",
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("messages", sa.Column("sent_at", sa.DateTime(), nullable=True))
    op.add_column("messages", sa.Column("delivered_at", sa.DateTime(), nullable=True))

    op.create_foreign_key(
        "fk_messages_audience_member_id",
        "messages", "audience_members",
        ["audience_member_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_messages_campaign_content_id",
        "messages", "campaign_contents",
        ["campaign_content_id"], ["id"],
        ondelete="SET NULL",
    )

    op.create_index("ix_messages_audience_member_id", "messages", ["audience_member_id"])
    op.create_index("ix_messages_provider_message_id", "messages", ["provider_message_id"])
    op.create_index("ix_messages_tracking_id", "messages", ["tracking_id"], unique=True)
    op.create_index("ix_messages_campaign_status", "messages", ["campaign_id", "status"])

    op.create_table(
        "channel_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mode", sa.String(length=10), nullable=False, server_default="mock"),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_channel_settings_id", "channel_settings", ["id"])
    op.create_index("ix_channel_settings_channel", "channel_settings", ["channel"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_channel_settings_channel", table_name="channel_settings")
    op.drop_index("ix_channel_settings_id", table_name="channel_settings")
    op.drop_table("channel_settings")

    op.drop_index("ix_messages_campaign_status", table_name="messages")
    op.drop_index("ix_messages_tracking_id", table_name="messages")
    op.drop_index("ix_messages_provider_message_id", table_name="messages")
    op.drop_index("ix_messages_audience_member_id", table_name="messages")
    op.drop_constraint("fk_messages_campaign_content_id", "messages", type_="foreignkey")
    op.drop_constraint("fk_messages_audience_member_id", "messages", type_="foreignkey")

    for column in (
        "delivered_at", "sent_at", "attempts", "error_message", "tracking_id",
        "provider_message_id", "recipient", "channel", "campaign_content_id",
        "audience_member_id",
    ):
        op.drop_column("messages", column)