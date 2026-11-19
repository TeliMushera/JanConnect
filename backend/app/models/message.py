from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Message(Base):
    """One message sent (or queued) to one recipient on one channel."""

    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_campaign_status", "campaign_id", "status"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
    )

    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("templates.id", ondelete="SET NULL"),
        nullable=True,
    )

    audience_member_id: Mapped[int | None] = mapped_column(
        ForeignKey("audience_members.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    campaign_content_id: Mapped[int | None] = mapped_column(
        ForeignKey("campaign_contents.id", ondelete="SET NULL"),
        nullable=True,
    )

    channel: Mapped[str] = mapped_column(
        String(30),
        default="SMS",
        server_default="SMS",
        nullable=False,
    )

    recipient: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    language: Mapped[str] = mapped_column(
        String(50),
        default="English",
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Queued -> Sent -> Delivered, or Failed
    status: Mapped[str] = mapped_column(
        String(30),
        default="Queued",
        nullable=False,
    )

    provider_message_id: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
        index=True,
    )

    tracking_id: Mapped[str | None] = mapped_column(
        String(36),
        unique=True,
        index=True,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )

    automated: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    next_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    campaign = relationship("Campaign")
    template = relationship("Template")
    audience_member = relationship("AudienceMember")