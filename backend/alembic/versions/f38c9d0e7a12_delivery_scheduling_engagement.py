"""Add scheduling, retries, feedback sentiment, and engagement events."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f38c9d0e7a12"
down_revision: Union[str, Sequence[str], None] = "a7d3f1c92b64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "campaigns",
        sa.Column("schedule_timezone", sa.String(length=64), nullable=False, server_default="UTC"),
    )
    op.add_column("campaigns", sa.Column("recurrence", sa.String(length=16), nullable=True))
    op.add_column("messages", sa.Column("next_attempt_at", sa.DateTime(), nullable=True))
    op.create_index("ix_messages_next_attempt_at", "messages", ["next_attempt_at"])
    op.add_column(
        "feedback",
        sa.Column("sentiment", sa.String(length=12), nullable=False, server_default="neutral"),
    )
    op.add_column(
        "feedback",
        sa.Column("sentiment_score", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "feedback",
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "engagement_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=20), nullable=False),
        sa.Column("language", sa.String(length=50), nullable=False, server_default="English"),
        sa.Column("device", sa.String(length=120), nullable=True),
        sa.Column("target_url", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_engagement_events_id", "engagement_events", ["id"])
    op.create_index("ix_engagement_events_message_id", "engagement_events", ["message_id"])
    op.create_index("ix_engagement_events_campaign_id", "engagement_events", ["campaign_id"])
    op.create_index("ix_engagement_events_created_at", "engagement_events", ["created_at"])
    op.create_index(
        "ix_engagement_campaign_type",
        "engagement_events",
        ["campaign_id", "event_type"],
    )
    op.create_table(
        "announcements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("campaign_content_id", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("is_emergency", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_content_id"], ["campaign_contents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_announcements_id", "announcements", ["id"])
    op.create_index("ix_announcements_campaign_id", "announcements", ["campaign_id"])
    op.create_index("ix_announcements_created_at", "announcements", ["created_at"])
    op.create_table(
        "tracked_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("target_url", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tracked_links_id", "tracked_links", ["id"])
    op.create_index("ix_tracked_links_message_id", "tracked_links", ["message_id"])
    op.create_index("ix_tracked_links_code", "tracked_links", ["code"], unique=True)
    op.create_index(
        "ix_tracked_links_message_target",
        "tracked_links",
        ["message_id", "target_url"],
    )


def downgrade() -> None:
    op.drop_index("ix_tracked_links_message_target", table_name="tracked_links")
    op.drop_index("ix_tracked_links_code", table_name="tracked_links")
    op.drop_index("ix_tracked_links_message_id", table_name="tracked_links")
    op.drop_index("ix_tracked_links_id", table_name="tracked_links")
    op.drop_table("tracked_links")
    op.drop_index("ix_announcements_created_at", table_name="announcements")
    op.drop_index("ix_announcements_campaign_id", table_name="announcements")
    op.drop_index("ix_announcements_id", table_name="announcements")
    op.drop_table("announcements")
    op.drop_index("ix_engagement_campaign_type", table_name="engagement_events")
    op.drop_index("ix_engagement_events_created_at", table_name="engagement_events")
    op.drop_index("ix_engagement_events_campaign_id", table_name="engagement_events")
    op.drop_index("ix_engagement_events_message_id", table_name="engagement_events")
    op.drop_index("ix_engagement_events_id", table_name="engagement_events")
    op.drop_table("engagement_events")
    op.drop_column("feedback", "is_resolved")
    op.drop_column("feedback", "sentiment_score")
    op.drop_column("feedback", "sentiment")
    op.drop_index("ix_messages_next_attempt_at", table_name="messages")
    op.drop_column("messages", "next_attempt_at")
    op.drop_column("campaigns", "recurrence")
    op.drop_column("campaigns", "schedule_timezone")
