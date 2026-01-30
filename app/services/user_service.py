from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.schemas.user import UserResponse, UserUpdate, UserPublic


class UserServiceError(Exception):
    def __init__(self, message: str, code: str):
        self.message = message
        self.code = code
        super().__init__(message)


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user(self, user_id: UUID) -> User:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise UserServiceError("User not found", "USER_NOT_FOUND")
        return user

    async def get_user_response(self, user_id: UUID) -> UserResponse:
        user = await self.get_user(user_id)
        return UserResponse.model_validate(user)

    async def get_user_public(self, user_id: UUID) -> UserPublic:
        user = await self.get_user(user_id)
        return UserPublic.model_validate(user)

    async def update_user(self, user_id: UUID, data: UserUpdate) -> UserResponse:
        user = await self.get_user(user_id)

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)

        await self.db.flush()
        return UserResponse.model_validate(user)

    async def search_users(
        self, query: str, current_user_id: UUID, limit: int = 20
    ) -> list[UserPublic]:
        result = await self.db.execute(
            select(User)
            .where(User.display_name.ilike(f"%{query}%"))
            .where(User.id != current_user_id)
            .where(User.is_active == True)
            .limit(limit)
        )
        users = result.scalars().all()
        return [UserPublic.model_validate(u) for u in users]
