from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import BuffaloEvent, User, Friendship
from app.models.friendship import FriendshipStatus
from app.schemas.buffalo import BuffaloCreate, BuffaloResponse, BuffaloFeedResponse
from app.schemas.user import UserPublic
from app.utils.storage import save_buffalo_photo, delete_buffalo_photo


class BuffaloServiceError(Exception):
    def __init__(self, message: str, code: str):
        self.message = message
        self.code = code
        super().__init__(message)


class BuffaloService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_buffalo(
        self, reporter_id: UUID, data: BuffaloCreate
    ) -> BuffaloResponse:
        if reporter_id == data.victim_id:
            raise BuffaloServiceError("Cannot buffalo yourself", "SELF_BUFFALO")

        # Check if victim exists
        result = await self.db.execute(select(User).where(User.id == data.victim_id))
        victim = result.scalar_one_or_none()
        if not victim:
            raise BuffaloServiceError("Victim not found", "USER_NOT_FOUND")

        # Check if they are friends
        u1, u2 = sorted([reporter_id, data.victim_id])
        result = await self.db.execute(
            select(Friendship).where(
                Friendship.user_id_1 == u1,
                Friendship.user_id_2 == u2,
                Friendship.status == FriendshipStatus.ACCEPTED.value,
            )
        )
        if not result.scalar_one_or_none():
            raise BuffaloServiceError("You can only buffalo friends", "NOT_FRIENDS")

        # Get reporter
        result = await self.db.execute(select(User).where(User.id == reporter_id))
        reporter = result.scalar_one_or_none()

        # Create buffalo event
        buffalo = BuffaloEvent(
            victim_id=data.victim_id,
            reporter_id=reporter_id,
            latitude=data.latitude,
            longitude=data.longitude,
            location_name=data.location_name,
        )
        self.db.add(buffalo)

        # Update counts
        victim.buffalo_count += 1
        reporter.reports_count += 1

        await self.db.flush()

        return BuffaloResponse(
            id=buffalo.id,
            victim=UserPublic.model_validate(victim),
            reporter=UserPublic.model_validate(reporter),
            photo_url=buffalo.photo_url,
            latitude=buffalo.latitude,
            longitude=buffalo.longitude,
            location_name=buffalo.location_name,
            created_at=buffalo.created_at,
        )

    async def get_feed(
        self, user_id: UUID, page: int = 1, limit: int = 20
    ) -> BuffaloFeedResponse:
        # Get all friends
        result = await self.db.execute(
            select(Friendship)
            .where(
                or_(
                    Friendship.user_id_1 == user_id,
                    Friendship.user_id_2 == user_id,
                )
            )
            .where(Friendship.status == FriendshipStatus.ACCEPTED.value)
        )
        friendships = result.scalars().all()

        friend_ids = set()
        for f in friendships:
            friend_ids.add(f.user_id_1 if f.user_id_2 == user_id else f.user_id_2)

        # Include user's own ID to see their events
        friend_ids.add(user_id)

        # Get buffalo events where victim or reporter is in friend list
        count_result = await self.db.execute(
            select(BuffaloEvent)
            .where(
                or_(
                    BuffaloEvent.victim_id.in_(friend_ids),
                    BuffaloEvent.reporter_id.in_(friend_ids),
                )
            )
        )
        all_events = count_result.scalars().all()
        total = len(all_events)

        # Get paginated results
        offset = (page - 1) * limit
        result = await self.db.execute(
            select(BuffaloEvent)
            .options(
                joinedload(BuffaloEvent.victim),
                joinedload(BuffaloEvent.reporter),
            )
            .where(
                or_(
                    BuffaloEvent.victim_id.in_(friend_ids),
                    BuffaloEvent.reporter_id.in_(friend_ids),
                )
            )
            .order_by(BuffaloEvent.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        events = result.scalars().unique().all()

        items = [
            BuffaloResponse(
                id=e.id,
                victim=UserPublic.model_validate(e.victim),
                reporter=UserPublic.model_validate(e.reporter),
                photo_url=e.photo_url,
                latitude=e.latitude,
                longitude=e.longitude,
                location_name=e.location_name,
                created_at=e.created_at,
            )
            for e in events
        ]

        pages = (total + limit - 1) // limit if total > 0 else 1

        return BuffaloFeedResponse(
            items=items,
            total=total,
            page=page,
            pages=pages,
            limit=limit,
        )

    async def get_buffalo(self, buffalo_id: UUID) -> BuffaloResponse:
        result = await self.db.execute(
            select(BuffaloEvent)
            .options(
                joinedload(BuffaloEvent.victim),
                joinedload(BuffaloEvent.reporter),
            )
            .where(BuffaloEvent.id == buffalo_id)
        )
        buffalo = result.scalar_one_or_none()

        if not buffalo:
            raise BuffaloServiceError("Buffalo event not found", "BUFFALO_NOT_FOUND")

        return BuffaloResponse(
            id=buffalo.id,
            victim=UserPublic.model_validate(buffalo.victim),
            reporter=UserPublic.model_validate(buffalo.reporter),
            photo_url=buffalo.photo_url,
            latitude=buffalo.latitude,
            longitude=buffalo.longitude,
            location_name=buffalo.location_name,
            created_at=buffalo.created_at,
        )

    async def upload_photo(
        self, buffalo_id: UUID, user_id: UUID, file: UploadFile
    ) -> BuffaloResponse:
        """Upload a photo for a buffalo event."""
        # Get the buffalo event
        result = await self.db.execute(
            select(BuffaloEvent)
            .options(
                joinedload(BuffaloEvent.victim),
                joinedload(BuffaloEvent.reporter),
            )
            .where(BuffaloEvent.id == buffalo_id)
        )
        buffalo = result.scalar_one_or_none()

        if not buffalo:
            raise BuffaloServiceError("Buffalo event not found", "BUFFALO_NOT_FOUND")

        # Only the reporter can upload a photo
        if buffalo.reporter_id != user_id:
            raise BuffaloServiceError(
                "Only the reporter can upload a photo", "NOT_BUFFALO_REPORTER"
            )

        # Delete old photo if exists
        if buffalo.photo_url:
            delete_buffalo_photo(buffalo.photo_url)

        # Save new photo
        photo_url = await save_buffalo_photo(file, buffalo_id)
        buffalo.photo_url = photo_url

        await self.db.flush()

        return BuffaloResponse(
            id=buffalo.id,
            victim=UserPublic.model_validate(buffalo.victim),
            reporter=UserPublic.model_validate(buffalo.reporter),
            photo_url=buffalo.photo_url,
            latitude=buffalo.latitude,
            longitude=buffalo.longitude,
            location_name=buffalo.location_name,
            created_at=buffalo.created_at,
        )

    async def delete_photo(self, buffalo_id: UUID, user_id: UUID) -> BuffaloResponse:
        """Delete the photo from a buffalo event."""
        # Get the buffalo event
        result = await self.db.execute(
            select(BuffaloEvent)
            .options(
                joinedload(BuffaloEvent.victim),
                joinedload(BuffaloEvent.reporter),
            )
            .where(BuffaloEvent.id == buffalo_id)
        )
        buffalo = result.scalar_one_or_none()

        if not buffalo:
            raise BuffaloServiceError("Buffalo event not found", "BUFFALO_NOT_FOUND")

        # Only the reporter can delete the photo
        if buffalo.reporter_id != user_id:
            raise BuffaloServiceError(
                "Only the reporter can delete the photo", "NOT_BUFFALO_REPORTER"
            )

        # Delete the photo file
        if buffalo.photo_url:
            delete_buffalo_photo(buffalo.photo_url)
            buffalo.photo_url = None
            await self.db.flush()

        return BuffaloResponse(
            id=buffalo.id,
            victim=UserPublic.model_validate(buffalo.victim),
            reporter=UserPublic.model_validate(buffalo.reporter),
            photo_url=buffalo.photo_url,
            latitude=buffalo.latitude,
            longitude=buffalo.longitude,
            location_name=buffalo.location_name,
            created_at=buffalo.created_at,
        )
