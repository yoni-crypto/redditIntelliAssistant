from app.routes.auth import router as auth_router
from app.routes.threads import router as threads_router
from app.routes.replies import router as replies_router
from app.routes.dashboard import router as dashboard_router

__all__ = [
    "auth_router",
    "threads_router",
    "replies_router",
    "dashboard_router",
]
