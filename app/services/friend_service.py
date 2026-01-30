from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import Friendship, User
from app.models.friendship import FriendshipStatus
from app.schemas.friendship import FriendshipResponse
from app.schemas.user import UserPublic


class FriendServiceError(Exception):
    def __init__(self, message: str, code: str):
        self.message = message
        self.code = code
        super().__init__(message)


class FriendService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_friends(self, user_id: UUID) -> list[FriendshipResponse]:
        result = await self.db.execute(
            select(Friendship)
            .options(joinedload(Friendship.user_1), joinedload(Friendship.user_2))
            .where(
                or_(
                    Friendship.user_id_1 == user_id,
                    Friendship.user_id_2 == user_id,
                )
            )
            .where(Friendship.status == FriendshipStatus.ACCEPTED.value)
        )
        friendships = result.scalars().unique().all()

        friends = []
        for f in friendships:
            # Get the other user
            other_user = f.user_2 if f.user_id_1 == user_id else f.user_1
            friends.append(
                FriendshipResponse(
                    id=f.id,
                    user=UserPublic.model_validate(other_user),
                    status=f.status,
                    is_requester=f.requester_id == user_id,
                    created_at=f.created_at,
                    accepted_at=f.accepted_at,
                )
            )
        return friends

    async def get_incoming_requests(self, user_id: UUID) -> list[FriendshipResponse]:
        result = await self.db.execute(
            select(Friendship)
            .options(joinedload(Friendship.user_1), joinedload(Friendship.user_2))
            .where(
                or_(
                    Friendship.user_id_1 == user_id,
                    Friendship.user_id_2 == user_id,
                )
            )
            .where(Friendship.status == FriendshipStatus.PENDING.value)
            .where(Friendship.requester_id != user_id)
        )
        friendships = result.scalars().unique().all()

        requests = []
        for f in friendships:
            other_user = f.user_2 if f.user_id_1 == user_id else f.user_1
            requests.append(
                FriendshipResponse(
                    id=f.id,
                    user=UserPublic.model_validate(other_user),
                    status=f.status,
                    is_requester=False,
                    created_at=f.created_at,
                    accepted_at=f.accepted_at,
                )
            )
        return requests

    async def get_outgoing_requests(self, user_id: UUID) -> list[FriendshipResponse]:
        result = await self.db.execute(
            select(Friendship)
            .options(joinedload(Friendship.user_1), joinedload(Friendship.user_2))
            .where(
                or_(
                    Friendship.user_id_1 == user_id,
                    Friendship.user_id_2 == user_id,
                )
            )
            .where(Friendship.status == FriendshipStatus.PENDING.value)
            .where(Friendship.requester_id == user_id)
        )
        friendships = result.scalars().unique().all()

        requests = []
        for f in friendships:
            other_user = f.user_2 if f.user_id_1 == user_id else f.user_1
            requests.append(
                FriendshipResponse(
                    id=f.id,
                    user=UserPublic.model_validate(other_user),
                    status=f.status,
                    is_requester=True,
                    created_at=f.created_at,
                    accepted_at=f.accepted_at,
                )
            )
        return requests

    async def send_friend_request(
        self, requester_id: UUID, target_id: UUID
    ) -> FriendshipResponse:
        if requester_id == target_id:
            raise FriendServiceError("Cannot send friend request to yourself", "SELF_FRIEND_REQUEST")

        # Check if target user exists
        result = await self.db.execute(select(User).where(User.id == target_id))
        target_user = result.scalar_one_or_none()
        if not target_user:
            raise FriendServiceError("User not found", "USER_NOT_FOUND")

        # Check if friendship already exists
        user_1, user_2 = sorted([requester_id, target_id])
        result = await self.db.execute(
            select(Friendship).where(
                and_(
                    Friendship.user_id_1 == user_1,
                    Friendship.user_id_2 == user_2,
                )
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if existing.status == FriendshipStatus.BLOCKED.value:
                raise FriendServiceError("Cannot send friend request", "BLOCKED_USER")
            raise FriendServiceError("Friendship already exists or pending", "FRIENDSHIP_EXISTS")

        # Create friendship request
        friendship = Friendship(
            user_id_1=user_1,
            user_id_2=user_2,
            requester_id=requester_id,
            status=FriendshipStatus.PENDING.value,
        )
        self.db.add(friendship)
        await self.db.flush()

        return FriendshipResponse(
            id=friendship.id,
            user=UserPublic.model_validate(target_user),
            status=friendship.status,
            is_requester=True,
            created_at=friendship.created_at,
            accepted_at=friendship.accepted_at,
        )

    async def accept_friend_request(
        self, user_id: UUID, friendship_id: UUID
    ) -> FriendshipResponse:
        result = await self.db.execute(
            select(Friendship)
            .options(joinedload(Friendship.user_1), joinedload(Friendship.user_2))
            .where(Friendship.id == friendship_id)
        )
        friendship = result.scalar_one_or_none()

        if not friendship:
            raise FriendServiceError("Friendship not found", "FRIENDSHIP_NOT_FOUND")

        # Verify user is part of this friendship and is NOT the requester
        if friendship.user_id_1 != user_id and friendship.user_id_2 != user_id:
            raise FriendServiceError("Friendship not found", "FRIENDSHIP_NOT_FOUND")

        if friendship.requester_id == user_id:
            raise FriendServiceError("Cannot accept your own request", "INVALID_OPERATION")

        if friendship.status != FriendshipStatus.PENDING.value:
            raise FriendServiceError("Request already processed", "INVALID_OPERATION")

        friendship.status = FriendshipStatus.ACCEPTED.value
        friendship.accepted_at = datetime.now(timezone.utc)

        other_user = (
            friendship.user_2 if friendship.user_id_1 == user_id else friendship.user_1
        )

        return FriendshipResponse(
            id=friendship.id,
            user=UserPublic.model_validate(other_user),
            status=friendship.status,
            is_requester=False,
            created_at=friendship.created_at,
            accepted_at=friendship.accepted_at,
        )

    async def reject_friend_request(self, user_id: UUID, friendship_id: UUID) -> None:
        result = await self.db.execute(
            select(Friendship).where(Friendship.id == friendship_id)
        )
        friendship = result.scalar_one_or_none()

        if not friendship:
            raise FriendServiceError("Friendship not found", "FRIENDSHIP_NOT_FOUND")

        if friendship.user_id_1 != user_id and friendship.user_id_2 != user_id:
            raise FriendServiceError("Friendship not found", "FRIENDSHIP_NOT_FOUND")

        if friendship.status != FriendshipStatus.PENDING.value:
            raise FriendServiceError("Request already processed", "INVALID_OPERATION")

        await self.db.delete(friendship)

    async def are_friends(self, user_id_1: UUID, user_id_2: UUID) -> bool:
        u1, u2 = sorted([user_id_1, user_id_2])
        result = await self.db.execute(
            select(Friendship).where(
                and_(
                    Friendship.user_id_1 == u1,
                    Friendship.user_id_2 == u2,
                    Friendship.status == FriendshipStatus.ACCEPTED.value,
                )
            )
        )
        return result.scalar_one_or_none() is not None
