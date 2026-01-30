from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class UserBase(BaseModel):
    display_name: str
    avatar_url: str | None = None
    dominant_hand: str = "right"


class UserResponse(UserBase):
    id: UUID
    email: EmailStr
    buffalo_count: int
    reports_count: int
    push_enabled: bool
    email_verified: bool
    is_active: bool
    created_at: datetime
    last_active_at: datetime

    class Config:
        from_attributes = True


class UserPublic(BaseModel):
    id: UUID
    display_name: str
    avatar_url: str | None = None
    buffalo_count: int
    reports_count: int

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    display_name: str | None = Field(None, min_length=2, max_length=100)
    avatar_url: str | None = None
    dominant_hand: str | None = Field(None, pattern="^(left|right)$")
    push_enabled: bool | None = None
