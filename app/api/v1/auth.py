from fastapi import APIRouter, HTTPException, status

from app.api.deps import AuthServiceDep, CurrentUserId
from app.schemas.auth import UserRegister, UserLogin, TokenResponse, RefreshTokenRequest
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthServiceError

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, auth_service: AuthServiceDep):
    """Register a new user account."""
    try:
        return await auth_service.register(data)
    except AuthServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT if e.code == "USER_ALREADY_EXISTS" else status.HTTP_400_BAD_REQUEST,
            detail={"message": e.message, "code": e.code},
        )


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, auth_service: AuthServiceDep):
    """Login with email and password."""
    try:
        return await auth_service.login(data.email, data.password)
    except AuthServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": e.message, "code": e.code},
        )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: RefreshTokenRequest, auth_service: AuthServiceDep):
    """Refresh access token using a refresh token."""
    try:
        return await auth_service.refresh_tokens(data.refresh_token)
    except AuthServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": e.message, "code": e.code},
        )


@router.post("/logout", response_model=MessageResponse)
async def logout(current_user_id: CurrentUserId, auth_service: AuthServiceDep):
    """Logout and invalidate all refresh tokens."""
    await auth_service.logout(current_user_id)
    return MessageResponse(message="Successfully logged out")
