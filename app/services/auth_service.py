from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, RefreshToken
from app.schemas.auth import UserRegister, TokenResponse
from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
)


class AuthServiceError(Exception):
    def __init__(self, message: str, code: str):
        self.message = message
        self.code = code
        super().__init__(message)


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, data: UserRegister) -> TokenResponse:
        # Check if email already exists
        result = await self.db.execute(select(User).where(User.email == data.email))
        if result.scalar_one_or_none():
            raise AuthServiceError("Email already registered", "USER_ALREADY_EXISTS")

        # Create user
        user = User(
            email=data.email,
            password_hash=hash_password(data.password),
            display_name=data.display_name,
        )
        self.db.add(user)
        await self.db.flush()

        # Generate tokens
        access_token = create_access_token(user.id)
        refresh_token_str, expires_at = create_refresh_token()

        # Store refresh token
        refresh_token = RefreshToken(
            user_id=user.id,
            token=refresh_token_str,
            expires_at=expires_at,
        )
        self.db.add(refresh_token)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token_str,
        )

    async def login(self, email: str, password: str) -> TokenResponse:
        # Find user
        result = await self.db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.password_hash):
            raise AuthServiceError("Invalid email or password", "INVALID_CREDENTIALS")

        if not user.is_active:
            raise AuthServiceError("Account is deactivated", "ACCOUNT_INACTIVE")

        # Update last active
        user.last_active_at = datetime.now(timezone.utc)

        # Generate tokens
        access_token = create_access_token(user.id)
        refresh_token_str, expires_at = create_refresh_token()

        # Store refresh token
        refresh_token = RefreshToken(
            user_id=user.id,
            token=refresh_token_str,
            expires_at=expires_at,
        )
        self.db.add(refresh_token)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token_str,
        )

    async def refresh_tokens(self, refresh_token_str: str) -> TokenResponse:
        # Find refresh token
        result = await self.db.execute(
            select(RefreshToken)
            .where(RefreshToken.token == refresh_token_str)
            .where(RefreshToken.revoked == False)
        )
        refresh_token = result.scalar_one_or_none()

        if not refresh_token:
            raise AuthServiceError("Invalid refresh token", "TOKEN_INVALID")

        if refresh_token.expires_at < datetime.now(timezone.utc):
            raise AuthServiceError("Refresh token expired", "TOKEN_EXPIRED")

        # Revoke old token
        refresh_token.revoked = True

        # Get user
        result = await self.db.execute(
            select(User).where(User.id == refresh_token.user_id)
        )
        user = result.scalar_one_or_none()

        if not user or not user.is_active:
            raise AuthServiceError("User not found or inactive", "USER_NOT_FOUND")

        # Generate new tokens
        access_token = create_access_token(user.id)
        new_refresh_token_str, expires_at = create_refresh_token()

        # Store new refresh token
        new_refresh_token = RefreshToken(
            user_id=user.id,
            token=new_refresh_token_str,
            expires_at=expires_at,
        )
        self.db.add(new_refresh_token)

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_token_str,
        )

    async def logout(self, user_id: UUID) -> None:
        # Revoke all refresh tokens for user
        result = await self.db.execute(
            select(RefreshToken)
            .where(RefreshToken.user_id == user_id)
            .where(RefreshToken.revoked == False)
        )
        tokens = result.scalars().all()
        for token in tokens:
            token.revoked = True
