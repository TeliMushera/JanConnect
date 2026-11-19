
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    title: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    campaign_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    objective: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    target_segments: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )

    channels: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(20), default="Normal", nullable=False
    )

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    start_date: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    end_date: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    schedule_timezone: Mapped[str] = mapped_column(
        String(64), default="UTC", nullable=False
    )

    recurrence: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(30), default="Draft", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    creator = relationship("User")
