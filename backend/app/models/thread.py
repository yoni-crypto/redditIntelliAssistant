from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base


class SubredditCache(Base):
    __tablename__ = "subreddit_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    subreddit_name = Column(String, unique=True, nullable=False, index=True)
    last_fetched = Column(DateTime(timezone=True), nullable=True)
    subreddit_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationship
    threads = relationship("ThreadCache", back_populates="subreddit")


class ThreadCache(Base):
    __tablename__ = "thread_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    subreddit_id = Column(Integer, ForeignKey("subreddit_cache.id", ondelete="SET NULL"), nullable=True)
    thread_id = Column(String, unique=True, nullable=False, index=True)
    title = Column(Text, nullable=False)
    content = Column(Text, nullable=True)
    author = Column(String, nullable=True)
    score = Column(Integer, default=0)
    comment_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), nullable=True)
    fetched_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    raw_json = Column(JSON, nullable=True)
    
    # Relationship
    subreddit = relationship("SubredditCache", back_populates="threads")
