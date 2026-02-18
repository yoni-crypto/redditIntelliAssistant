from pydantic import BaseModel, HttpUrl
from typing import Optional, List, Dict, Any
from datetime import datetime


# Thread Schemas
class ThreadFetchRequest(BaseModel):
    url: str


class ThreadResponse(BaseModel):
    id: int
    thread_id: str
    title: str
    content: Optional[str]
    author: Optional[str]
    subreddit: str
    score: int
    comment_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class ThreadContextResponse(BaseModel):
    dominant_tone: str
    engagement_pattern: str
    main_topics: List[str]
    controversy_level: str
    comment_velocity: str


# Reply Schemas
class ReplyGenerateRequest(BaseModel):
    thread_id: int
    strategies: List[str] = ['informative']


class ReplySuggestion(BaseModel):
    strategy: str
    text: str
    confidence: float


class ReplyGenerateResponse(BaseModel):
    thread_id: int
    suggestions: List[ReplySuggestion]


class ReplyUpdateRequest(BaseModel):
    edited_text: Optional[str] = None
    rating: Optional[int] = None


class ReplyMarkUsedRequest(BaseModel):
    reddit_comment_id: str


# Saved Thread Schemas
class SaveThreadRequest(BaseModel):
    notes: Optional[str] = None


# Dashboard Schemas
class DashboardStatsResponse(BaseModel):
    total_suggestions: int
    suggestions_used: int
    avg_rating: Optional[float]
    total_karma: int


# User Schemas
class UserResponse(BaseModel):
    id: int
    username: str
    email: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True
