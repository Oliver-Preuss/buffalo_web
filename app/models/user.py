import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, Integer, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    dominant_hand: Mapped[str] = mapped_column(String(10), default="right")
    buffalo_count: Mapped[int] = mapped_column(Integer, default=0)
    reports_count: Mapped[int] = mapped_column(Integer, default=0)
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    buffalo_events_received = relationship(
        "BuffaloEvent", back_populates="victim", foreign_keys="BuffaloEvent.victim_id"
    )
    buffalo_events_reported = relationship(
        "BuffaloEvent", back_populates="reporter", foreign_keys="BuffaloEvent.reporter_id"
    )

    def __repr__(self) -> str:
        return f"<User {self.display_name} ({self.email})>"
