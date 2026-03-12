from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routes import (
    auth_router, 
    threads_router, 
    replies_router, 
    dashboard_router,
    subreddit_router,
    growth_router,
    conversations_router
)

app = FastAPI(
    title="RedditIntelliAssistant API",
    description="Personal Reddit intelligence tool for analyzing posts and generating reply suggestions",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(threads_router)
app.include_router(replies_router)
app.include_router(dashboard_router)
app.include_router(subreddit_router)
app.include_router(growth_router)
app.include_router(conversations_router)


@app.get("/")
def read_root():
    return {
        "message": "RedditIntelliAssistant API",
        "version": "1.0.0",
        "status": "running",
        "reddit_api": "Using ScrapeCreators API (100 credits)",
        "note": "Reddit OAuth ready for when you get approval"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
