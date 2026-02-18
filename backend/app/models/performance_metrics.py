from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.sql import func
from app.db.base import Base


class PerformanceMetrics(Base):
    __tablename__ = "performance_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    generation_log_id = Column(Integer, ForeignKey("generation_logs.id", ondelete="CASCADE"), nullable=False, index=True)
    reddit_comment_id = Column(String, unique=True, nullable=True, index=True)
    upvotes = Column(Integer, default=0)
    downvotes = Column(Integer, default=0)
    reply_count = Column(Integer, default=0)
    user_feedback = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
