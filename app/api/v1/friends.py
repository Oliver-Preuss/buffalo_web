from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.api.deps import FriendServiceDep, CurrentUserId
from app.schemas.friendship import FriendRequest, FriendshipResponse, FriendListResponse
from app.schemas.common import MessageResponse
from app.services.friend_service import FriendServiceError

router = APIRouter()


@router.get("/", response_model=FriendListResponse)
async def get_friends(
    current_user_id: CurrentUserId,
    friend_service: FriendServiceDep,
):
    """Get all accepted friends."""
    friends = await friend_service.get_friends(current_user_id)
    return FriendListResponse(friends=friends, total=len(friends))


@router.get("/requests/incoming", response_model=list[FriendshipResponse])
async def get_incoming_requests(
    current_user_id: CurrentUserId,
    friend_service: FriendServiceDep,
):
    """Get incoming friend requests."""
    return await friend_service.get_incoming_requests(current_user_id)


@router.get("/requests/outgoing", response_model=list[FriendshipResponse])
async def get_outgoing_requests(
    current_user_id: CurrentUserId,
    friend_service: FriendServiceDep,
):
    """Get outgoing friend requests."""
    return await friend_service.get_outgoing_requests(current_user_id)


@router.post("/request", response_model=FriendshipResponse, status_code=status.HTTP_201_CREATED)
async def send_friend_request(
    data: FriendRequest,
    current_user_id: CurrentUserId,
    friend_service: FriendServiceDep,
):
    """Send a friend request to another user."""
    try:
        return await friend_service.send_friend_request(current_user_id, data.user_id)
    except FriendServiceError as e:
        status_code = status.HTTP_400_BAD_REQUEST
        if e.code == "USER_NOT_FOUND":
            status_code = status.HTTP_404_NOT_FOUND
        elif e.code in ("FRIENDSHIP_EXISTS", "BLOCKED_USER"):
            status_code = status.HTTP_409_CONFLICT
        raise HTTPException(
            status_code=status_code,
            detail={"message": e.message, "code": e.code},
        )


@router.post("/accept/{friendship_id}", response_model=FriendshipResponse)
async def accept_friend_request(
    friendship_id: UUID,
    current_user_id: CurrentUserId,
    friend_service: FriendServiceDep,
):
    """Accept a friend request."""
    try:
        return await friend_service.accept_friend_request(current_user_id, friendship_id)
    except FriendServiceError as e:
        status_code = status.HTTP_400_BAD_REQUEST
        if e.code == "FRIENDSHIP_NOT_FOUND":
            status_code = status.HTTP_404_NOT_FOUND
        raise HTTPException(
            status_code=status_code,
            detail={"message": e.message, "code": e.code},
        )


@router.post("/reject/{friendship_id}", response_model=MessageResponse)
async def reject_friend_request(
    friendship_id: UUID,
    current_user_id: CurrentUserId,
    friend_service: FriendServiceDep,
):
    """Reject a friend request."""
    try:
        await friend_service.reject_friend_request(current_user_id, friendship_id)
        return MessageResponse(message="Friend request rejected")
    except FriendServiceError as e:
        status_code = status.HTTP_400_BAD_REQUEST
        if e.code == "FRIENDSHIP_NOT_FOUND":
            status_code = status.HTTP_404_NOT_FOUND
        raise HTTPException(
            status_code=status_code,
            detail={"message": e.message, "code": e.code},
        )
