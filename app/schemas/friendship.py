from datetime import datetime
from uuid import UUID
from pydantic import BaseModel

from app.schemas.user import UserPublic


class FriendRequest(BaseModel):
    user_id: UUID


class FriendshipResponse(BaseModel):
    id: UUID
    user: UserPublic
    status: str
    is_requester: bool
    created_at: datetime
    accepted_at: datetime | None = None

    class Config:
        from_attributes = True


class FriendListResponse(BaseModel):
    friends: list[FriendshipResponse]
    total: int
