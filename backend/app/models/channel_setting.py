from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ChannelSetting(Base):
    __tablename__ = "channel_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    channel: Mapped[str] = mapped_column(
        String(30), unique=True, index=True, nullable=False
    )

    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # "mock" = nothing leaves the server (demo mode), "live" = real provider.
    mode: Mapped[str] = mapped_column(String(10), default="mock", nullable=False)

    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    updated_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )