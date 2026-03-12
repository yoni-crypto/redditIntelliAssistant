from app.routes.auth import router as auth_router
from app.routes.threads import router as threads_router
from app.routes.replies import router as replies_router
from app.routes.dashboard import router as dashboard_router
from app.routes.subreddit import router as subreddit_router
from app.routes.growth import router as growth_router
from app.routes.conversations import router as conversations_router

__all__ = [
    "auth_router",
    "threads_router",
    "replies_router",
    "dashboard_router",
    "subreddit_router",
    "growth_router",
    "conversations_router",
]
