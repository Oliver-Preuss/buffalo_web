from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query, UploadFile, File

from app.api.deps import BuffaloServiceDep, CurrentUserId
from app.schemas.buffalo import BuffaloCreate, BuffaloResponse, BuffaloFeedResponse
from app.schemas.common import MessageResponse
from app.services.buffalo_service import BuffaloServiceError

router = APIRouter()


@router.post("/", response_model=BuffaloResponse, status_code=status.HTTP_201_CREATED)
async def create_buffalo(
    data: BuffaloCreate,
    current_user_id: CurrentUserId,
    buffalo_service: BuffaloServiceDep,
):
    """Report a new Buffalo event."""
    try:
        return await buffalo_service.create_buffalo(current_user_id, data)
    except BuffaloServiceError as e:
        status_code = status.HTTP_400_BAD_REQUEST
        if e.code == "USER_NOT_FOUND":
            status_code = status.HTTP_404_NOT_FOUND
        elif e.code == "NOT_FRIENDS":
            status_code = status.HTTP_403_FORBIDDEN
        raise HTTPException(
            status_code=status_code,
            detail={"message": e.message, "code": e.code},
        )


@router.get("/feed", response_model=BuffaloFeedResponse)
async def get_feed(
    current_user_id: CurrentUserId,
    buffalo_service: BuffaloServiceDep,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """Get activity feed with Buffalo events from friends."""
    return await buffalo_service.get_feed(current_user_id, page, limit)


@router.get("/{buffalo_id}", response_model=BuffaloResponse)
async def get_buffalo(
    buffalo_id: UUID,
    current_user_id: CurrentUserId,
    buffalo_service: BuffaloServiceDep,
):
    """Get a specific Buffalo event."""
    try:
        return await buffalo_service.get_buffalo(buffalo_id)
    except BuffaloServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": e.message, "code": e.code},
        )


@router.post("/{buffalo_id}/photo", response_model=BuffaloResponse)
async def upload_buffalo_photo(
    buffalo_id: UUID,
    current_user_id: CurrentUserId,
    buffalo_service: BuffaloServiceDep,
    file: UploadFile = File(..., description="Image file (JPEG, PNG, or WebP, max 10MB)"),
):
    """
    Upload a photo for a Buffalo event.

    Only the reporter of the Buffalo event can upload a photo.
    Uploading a new photo will replace any existing photo.

    Supported formats: JPEG, PNG, WebP
    Maximum file size: 10MB
    """
    try:
        return await buffalo_service.upload_photo(buffalo_id, current_user_id, file)
    except BuffaloServiceError as e:
        status_code = status.HTTP_400_BAD_REQUEST
        if e.code == "BUFFALO_NOT_FOUND":
            status_code = status.HTTP_404_NOT_FOUND
        elif e.code == "NOT_BUFFALO_REPORTER":
            status_code = status.HTTP_403_FORBIDDEN
        raise HTTPException(
            status_code=status_code,
            detail={"message": e.message, "code": e.code},
        )


@router.delete("/{buffalo_id}/photo", response_model=BuffaloResponse)
async def delete_buffalo_photo(
    buffalo_id: UUID,
    current_user_id: CurrentUserId,
    buffalo_service: BuffaloServiceDep,
):
    """
    Delete the photo from a Buffalo event.

    Only the reporter of the Buffalo event can delete the photo.
    """
    try:
        return await buffalo_service.delete_photo(buffalo_id, current_user_id)
    except BuffaloServiceError as e:
        status_code = status.HTTP_400_BAD_REQUEST
        if e.code == "BUFFALO_NOT_FOUND":
            status_code = status.HTTP_404_NOT_FOUND
        elif e.code == "NOT_BUFFALO_REPORTER":
            status_code = status.HTTP_403_FORBIDDEN
        raise HTTPException(
            status_code=status_code,
            detail={"message": e.message, "code": e.code},
        )
