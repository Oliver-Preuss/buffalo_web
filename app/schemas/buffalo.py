from datetime import datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field

from app.schemas.user import UserPublic


class BuffaloCreate(BaseModel):
    victim_id: UUID
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    location_name: str | None = Field(None, max_length=255)


class BuffaloResponse(BaseModel):
    id: UUID
    victim: UserPublic
    reporter: UserPublic
    photo_url: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    location_name: str | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class BuffaloFeedResponse(BaseModel):
    items: list[BuffaloResponse]
    total: int
    page: int
    pages: int
    limit: int
