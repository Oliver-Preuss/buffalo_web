from fastapi import APIRouter, Query

from app.api.deps import LeaderboardServiceDep, CurrentUserId
from app.schemas.leaderboard import LeaderboardResponse, LeaderboardPeriod

router = APIRouter()


@router.get("/victims", response_model=LeaderboardResponse)
async def get_victims_leaderboard(
    current_user_id: CurrentUserId,
    leaderboard_service: LeaderboardServiceDep,
    period: LeaderboardPeriod = Query(LeaderboardPeriod.ALL, description="Time period filter"),
    friends_only: bool = Query(False, description="Only show friends in leaderboard"),
    limit: int = Query(20, ge=1, le=100, description="Number of entries to return"),
):
    """
    Get leaderboard of users with the most Buffalo events (victims).
    
    Returns a ranked list of users sorted by how many times they've been buffalo'd.
    Includes the current user's rank if not in the top results.
    """
    return await leaderboard_service.get_victims_leaderboard(
        current_user_id=current_user_id,
        period=period,
        friends_only=friends_only,
        limit=limit,
    )


@router.get("/reporters", response_model=LeaderboardResponse)
async def get_reporters_leaderboard(
    current_user_id: CurrentUserId,
    leaderboard_service: LeaderboardServiceDep,
    period: LeaderboardPeriod = Query(LeaderboardPeriod.ALL, description="Time period filter"),
    friends_only: bool = Query(False, description="Only show friends in leaderboard"),
    limit: int = Query(20, ge=1, le=100, description="Number of entries to return"),
):
    """
    Get leaderboard of users who reported the most Buffalo events.
    
    Returns a ranked list of users sorted by how many buffalos they've reported.
    Includes the current user's rank if not in the top results.
    """
    return await leaderboard_service.get_reporters_leaderboard(
        current_user_id=current_user_id,
        period=period,
        friends_only=friends_only,
        limit=limit,
    )
