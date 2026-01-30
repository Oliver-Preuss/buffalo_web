from pydantic import BaseModel
from enum import Enum

from app.schemas.user import UserPublic


class LeaderboardPeriod(str, Enum):
    ALL = "all"
    MONTH = "month"
    WEEK = "week"


class LeaderboardEntry(BaseModel):
    rank: int
    user: UserPublic
    count: int

    class Config:
        from_attributes = True


class LeaderboardResponse(BaseModel):
    entries: list[LeaderboardEntry]
    current_user_entry: LeaderboardEntry | None = None
    period: str

    class Config:
        from_attributes = True
