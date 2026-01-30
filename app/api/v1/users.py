from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.deps import UserServiceDep, CurrentUserId
from app.schemas.user import UserResponse, UserUpdate, UserPublic
from app.services.user_service import UserServiceError

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user(
    current_user_id: CurrentUserId,
    user_service: UserServiceDep,
):
    """Get current authenticated user profile."""
    try:
        return await user_service.get_user_response(current_user_id)
    except UserServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": e.message, "code": e.code},
        )


@router.patch("/me", response_model=UserResponse)
async def update_current_user(
    data: UserUpdate,
    current_user_id: CurrentUserId,
    user_service: UserServiceDep,
):
    """Update current user profile."""
    try:
        return await user_service.update_user(current_user_id, data)
    except UserServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": e.message, "code": e.code},
        )


@router.get("/search", response_model=list[UserPublic])
async def search_users(
    current_user_id: CurrentUserId,
    user_service: UserServiceDep,
    q: str = Query(..., min_length=1, max_length=100, description="Search query"),
    limit: int = Query(20, ge=1, le=50),
):
    """Search users by display name."""
    return await user_service.search_users(q, current_user_id, limit)


@router.get("/{user_id}", response_model=UserPublic)
async def get_user(
    user_id: UUID,
    current_user_id: CurrentUserId,
    user_service: UserServiceDep,
):
    """Get public profile of a user."""
    try:
        return await user_service.get_user_public(user_id)
    except UserServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": e.message, "code": e.code},
        )
