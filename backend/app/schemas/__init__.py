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


class ReplyRefineRequest(BaseModel):
    thread_id: int
    original_suggestion: str
    strategy: str
    refine_request: str


class ReplyRefineResponse(BaseModel):
    strategy: str
    text: str
    confidence: float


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


# Growth Guide Schemas
class GrowthProfileResponse(BaseModel):
    id: int
    reddit_username: Optional[str]
    current_karma: int
    account_age_days: int
    current_tier: int
    current_phase: str
    tasks_completed_today: int
    total_tasks_completed: int
    current_streak: int
    best_streak: int
    is_email_verified: bool
    has_avatar: bool
    has_bio: bool
    setup_complete: bool
    last_task_date: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class GrowthProfileUpdateRequest(BaseModel):
    reddit_username: Optional[str] = None
    current_karma: Optional[int] = None
    is_email_verified: Optional[bool] = None
    has_avatar: Optional[bool] = None
    has_bio: Optional[bool] = None
    setup_complete: Optional[bool] = None


class DailyTaskResponse(BaseModel):
    id: int
    task_type: str
    title: str
    description: Optional[str]
    subreddit: Optional[str]
    thread_url: Optional[str]
    thread_id: Optional[str]
    suggested_reply: Optional[str]
    strategy: Optional[str]
    difficulty: int
    expected_karma: int
    karma_earned: Optional[int]
    is_completed: bool
    completed_at: Optional[datetime]
    task_date: datetime
    
    class Config:
        from_attributes = True


class CompleteTaskRequest(BaseModel):
    karma_earned: Optional[int] = None


class SubredditRecommendationResponse(BaseModel):
    id: int
    subreddit_name: str
    tier: int
    category: Optional[str]
    min_karma: int
    description: Optional[str]
    is_beginner_friendly: bool
    has_low_restrictions: bool
    
    class Config:
        from_attributes = True


class GrowthStatsResponse(BaseModel):
    current_karma: int
    account_age_days: int
    current_tier: int
    current_phase: str
    tasks_completed_today: int
    total_tasks_completed: int
    current_streak: int
    best_streak: int
    karma_needed_next_tier: int
    next_tier: int
    risk_level: str
    daily_limit: int


# Conversation Tree Schemas
class UserCommunityResponse(BaseModel):
    id: int
    subreddit_name: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    subscribers: int = 0
    rules: Optional[List[Dict[str, Any]]] = None
    posting_guidelines: Optional[str] = None
    allowed_post_types: Optional[List[str]] = None
    is_analyzed: bool = False
    is_active: bool
    priority: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class AddCommunityRequest(BaseModel):
    subreddit_name: str
    priority: Optional[int] = 1


class CommunityDetailResponse(BaseModel):
    community: UserCommunityResponse
    trending_posts: List[Dict[str, Any]]
    user_posts: List[Dict[str, Any]]
    total_user_posts: int


class PostSuggestionResponse(BaseModel):
    id: int
    subreddit: str
    title: str
    content: str
    post_type: str
    strategy: Optional[str]
    reasoning: Optional[str]
    is_used: bool
    karma_received: Optional[int]
    created_at: datetime
    
    class Config:
        from_attributes = True


class GeneratePostSuggestionsRequest(BaseModel):
    subreddits: List[str]
    count: Optional[int] = 3


class ConversationNodeResponse(BaseModel):
    id: int
    tree_id: int
    parent_node_id: Optional[int]
    node_type: str
    depth: int
    content: str
    author: Optional[str]
    reddit_url: Optional[str]
    suggested_responses: Optional[List[Dict[str, Any]]]
    is_posted: bool
    karma: int
    created_at: datetime
    children: Optional[List['ConversationNodeResponse']] = None
    
    class Config:
        from_attributes = True


ConversationNodeResponse.model_rebuild()


class ConversationTreeResponse(BaseModel):
    id: int
    subreddit: str
    reddit_post_id: Optional[str]
    reddit_post_url: Optional[str]
    title: str
    status: str
    total_karma: int
    created_at: datetime
    root_node: Optional[ConversationNodeResponse]
    
    class Config:
        from_attributes = True


class CreateConversationRequest(BaseModel):
    subreddit: str
    title: str
    content: str
    post_suggestion_id: Optional[int] = None


class AddReplyRequest(BaseModel):
    content: str
    author: str


class AddMyResponseRequest(BaseModel):
    content: str


class GenerateReplySuggestionsRequest(BaseModel):
    node_id: int
    context: Optional[str] = None


class MarkPostedRequest(BaseModel):
    reddit_url: str
    karma: Optional[int] = None
