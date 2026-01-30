from fastapi import APIRouter

from app.api.v1 import auth, users, friends, buffalos, leaderboard

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(friends.router, prefix="/friends", tags=["Friends"])
api_router.include_router(buffalos.router, prefix="/buffalos", tags=["Buffalos"])
api_router.include_router(leaderboard.router, prefix="/leaderboard", tags=["Leaderboard"])
