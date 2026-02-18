from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean, CheckConstraint
from sqlalchemy.sql import func
from app.db.base import Base


class GenerationLog(Base):
    __tablename__ = "generation_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    thread_id = Column(Integer, ForeignKey("thread_cache.id", ondelete="CASCADE"), nullable=False, index=True)
    strategy = Column(String, nullable=False, index=True)
    generated_text = Column(Text, nullable=False)
    edited_text = Column(Text, nullable=True)
    was_used = Column(Boolean, default=False)
    user_rating = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    __table_args__ = (
        CheckConstraint('user_rating >= 1 AND user_rating <= 5', name='check_rating_range'),
    )
