from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base


class GrowthProfile(Base):
    __tablename__ = "growth_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    
    reddit_username = Column(String, nullable=True)
    current_karma = Column(Integer, default=0)
    account_age_days = Column(Integer, default=0)
    
    current_tier = Column(Integer, default=1)
    current_phase = Column(String, default="lurking")
    
    tasks_completed_today = Column(Integer, default=0)
    total_tasks_completed = Column(Integer, default=0)
    current_streak = Column(Integer, default=0)
    best_streak = Column(Integer, default=0)
    
    is_email_verified = Column(Boolean, default=False)
    has_avatar = Column(Boolean, default=False)
    has_bio = Column(Boolean, default=False)
    setup_complete = Column(Boolean, default=False)
    
    last_task_date = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class DailyTask(Base):
    __tablename__ = "daily_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    task_type = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    
    subreddit = Column(String, nullable=True)
    thread_url = Column(String, nullable=True)
    thread_id = Column(String, nullable=True)
    
    suggested_reply = Column(Text, nullable=True)
    strategy = Column(String, nullable=True)
    
    difficulty = Column(Integer, default=1)
    expected_karma = Column(Integer, default=10)
    
    karma_earned = Column(Integer, nullable=True)
    
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    task_date = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SubredditRecommendation(Base):
    __tablename__ = "subreddit_recommendations"
    
    id = Column(Integer, primary_key=True, index=True)
    
    subreddit_name = Column(String, nullable=False, unique=True)
    tier = Column(Integer, nullable=False)
    category = Column(String, nullable=True)
    
    min_karma = Column(Integer, default=0)
    description = Column(Text, nullable=True)
    
    is_beginner_friendly = Column(Boolean, default=False)
    has_low_restrictions = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
