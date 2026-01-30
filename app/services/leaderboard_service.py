from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, BuffaloEvent, Friendship
from app.models.friendship import FriendshipStatus
from app.schemas.leaderboard import LeaderboardEntry, LeaderboardResponse, LeaderboardPeriod
from app.schemas.user import UserPublic


class LeaderboardService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _get_period_start(self, period: LeaderboardPeriod) -> datetime | None:
        """Get the start datetime for the given period."""
        now = datetime.now(timezone.utc)
        
        if period == LeaderboardPeriod.WEEK:
            return now - timedelta(days=7)
        elif period == LeaderboardPeriod.MONTH:
            return now - timedelta(days=30)
        else:  # ALL
            return None

    async def _get_friend_ids(self, user_id: UUID) -> set[UUID]:
        """Get IDs of all friends for a user."""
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
        
        # Include the user themselves
        friend_ids.add(user_id)
        
        return friend_ids

    async def get_victims_leaderboard(
        self,
        current_user_id: UUID,
        period: LeaderboardPeriod = LeaderboardPeriod.ALL,
        friends_only: bool = False,
        limit: int = 20,
    ) -> LeaderboardResponse:
        """
        Get leaderboard of users with the most buffalo events (victims).
        """
        period_start = self._get_period_start(period)
        
        # Build the query for counting buffalos per user
        query = (
            select(
                User.id,
                User.email,
                User.display_name,
                User.avatar_url,
                User.buffalo_count,
                User.reports_count,
                func.count(BuffaloEvent.id).label("event_count"),
            )
            .join(BuffaloEvent, BuffaloEvent.victim_id == User.id)
            .where(User.is_active == True)
            .group_by(User.id)
            .order_by(func.count(BuffaloEvent.id).desc())
        )

        # Apply period filter
        if period_start:
            query = query.where(BuffaloEvent.created_at >= period_start)

        # Apply friends filter
        if friends_only:
            friend_ids = await self._get_friend_ids(current_user_id)
            query = query.where(User.id.in_(friend_ids))

        # Execute query with limit
        result = await self.db.execute(query.limit(limit))
        rows = result.all()

        # Build entries with ranks
        entries = []
        current_user_entry = None
        
        for rank, row in enumerate(rows, start=1):
            user_public = UserPublic(
                id=row.id,
                display_name=row.display_name,
                avatar_url=row.avatar_url,
                buffalo_count=row.buffalo_count,
                reports_count=row.reports_count,
            )
            
            entry = LeaderboardEntry(
                rank=rank,
                user=user_public,
                count=row.event_count,
            )
            entries.append(entry)
            
            if row.id == current_user_id:
                current_user_entry = entry

        # If current user not in top results, find their rank
        if current_user_entry is None:
            current_user_entry = await self._get_user_victim_rank(
                current_user_id, period_start, friends_only
            )

        return LeaderboardResponse(
            entries=entries,
            current_user_entry=current_user_entry,
            period=period.value,
        )

    async def get_reporters_leaderboard(
        self,
        current_user_id: UUID,
        period: LeaderboardPeriod = LeaderboardPeriod.ALL,
        friends_only: bool = False,
        limit: int = 20,
    ) -> LeaderboardResponse:
        """
        Get leaderboard of users who reported the most buffalos.
        """
        period_start = self._get_period_start(period)
        
        # Build the query for counting reports per user
        query = (
            select(
                User.id,
                User.email,
                User.display_name,
                User.avatar_url,
                User.buffalo_count,
                User.reports_count,
                func.count(BuffaloEvent.id).label("event_count"),
            )
            .join(BuffaloEvent, BuffaloEvent.reporter_id == User.id)
            .where(User.is_active == True)
            .group_by(User.id)
            .order_by(func.count(BuffaloEvent.id).desc())
        )

        # Apply period filter
        if period_start:
            query = query.where(BuffaloEvent.created_at >= period_start)

        # Apply friends filter
        if friends_only:
            friend_ids = await self._get_friend_ids(current_user_id)
            query = query.where(User.id.in_(friend_ids))

        # Execute query with limit
        result = await self.db.execute(query.limit(limit))
        rows = result.all()

        # Build entries with ranks
        entries = []
        current_user_entry = None
        
        for rank, row in enumerate(rows, start=1):
            user_public = UserPublic(
                id=row.id,
                display_name=row.display_name,
                avatar_url=row.avatar_url,
                buffalo_count=row.buffalo_count,
                reports_count=row.reports_count,
            )
            
            entry = LeaderboardEntry(
                rank=rank,
                user=user_public,
                count=row.event_count,
            )
            entries.append(entry)
            
            if row.id == current_user_id:
                current_user_entry = entry

        # If current user not in top results, find their rank
        if current_user_entry is None:
            current_user_entry = await self._get_user_reporter_rank(
                current_user_id, period_start, friends_only
            )

        return LeaderboardResponse(
            entries=entries,
            current_user_entry=current_user_entry,
            period=period.value,
        )

    async def _get_user_victim_rank(
        self, user_id: UUID, period_start: datetime | None, friends_only: bool
    ) -> LeaderboardEntry | None:
        """Get the current user's rank as a victim."""
        # Get user's buffalo count for the period
        query = (
            select(func.count(BuffaloEvent.id))
            .where(BuffaloEvent.victim_id == user_id)
        )
        
        if period_start:
            query = query.where(BuffaloEvent.created_at >= period_start)
        
        result = await self.db.execute(query)
        user_count = result.scalar() or 0
        
        if user_count == 0:
            return None
        
        # Count how many users have more buffalos
        rank_query = (
            select(func.count(func.distinct(BuffaloEvent.victim_id)))
            .join(User, User.id == BuffaloEvent.victim_id)
            .where(User.is_active == True)
        )
        
        if period_start:
            rank_query = rank_query.where(BuffaloEvent.created_at >= period_start)
        
        # Subquery to get counts per user
        subquery = (
            select(
                BuffaloEvent.victim_id,
                func.count(BuffaloEvent.id).label("cnt")
            )
            .group_by(BuffaloEvent.victim_id)
        )
        
        if period_start:
            subquery = subquery.where(BuffaloEvent.created_at >= period_start)
        
        subquery = subquery.subquery()
        
        # Count users with higher count
        higher_count_query = (
            select(func.count())
            .select_from(subquery)
            .where(subquery.c.cnt > user_count)
        )
        
        result = await self.db.execute(higher_count_query)
        users_above = result.scalar() or 0
        rank = users_above + 1
        
        # Get user info
        user_result = await self.db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        
        if not user:
            return None
        
        return LeaderboardEntry(
            rank=rank,
            user=UserPublic(
                id=user.id,
                display_name=user.display_name,
                avatar_url=user.avatar_url,
                buffalo_count=user.buffalo_count,
                reports_count=user.reports_count,
            ),
            count=user_count,
        )

    async def _get_user_reporter_rank(
        self, user_id: UUID, period_start: datetime | None, friends_only: bool
    ) -> LeaderboardEntry | None:
        """Get the current user's rank as a reporter."""
        # Get user's report count for the period
        query = (
            select(func.count(BuffaloEvent.id))
            .where(BuffaloEvent.reporter_id == user_id)
        )
        
        if period_start:
            query = query.where(BuffaloEvent.created_at >= period_start)
        
        result = await self.db.execute(query)
        user_count = result.scalar() or 0
        
        if user_count == 0:
            return None
        
        # Subquery to get counts per user
        subquery = (
            select(
                BuffaloEvent.reporter_id,
                func.count(BuffaloEvent.id).label("cnt")
            )
            .group_by(BuffaloEvent.reporter_id)
        )
        
        if period_start:
            subquery = subquery.where(BuffaloEvent.created_at >= period_start)
        
        subquery = subquery.subquery()
        
        # Count users with higher count
        higher_count_query = (
            select(func.count())
            .select_from(subquery)
            .where(subquery.c.cnt > user_count)
        )
        
        result = await self.db.execute(higher_count_query)
        users_above = result.scalar() or 0
        rank = users_above + 1
        
        # Get user info
        user_result = await self.db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        
        if not user:
            return None
        
        return LeaderboardEntry(
            rank=rank,
            user=UserPublic(
                id=user.id,
                display_name=user.display_name,
                avatar_url=user.avatar_url,
                buffalo_count=user.buffalo_count,
                reports_count=user.reports_count,
            ),
            count=user_count,
        )
