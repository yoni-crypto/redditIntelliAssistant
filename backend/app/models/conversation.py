from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base


class CachedSubredditPost(Base):
    __tablename__ = "cached_subreddit_posts"
    
    id = Column(Integer, primary_key=True, index=True)
    subreddit = Column(String, nullable=False, index=True)
    
    reddit_post_id = Column(String, nullable=False, unique=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=True)
    author = Column(String, nullable=True)
    score = Column(Integer, default=0)
    num_comments = Column(Integer, default=0)
    permalink = Column(String, nullable=True)
    
    cached_at = Column(DateTime(timezone=True), server_default=func.now())


class UserCommunity(Base):
    __tablename__ = "user_communities"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subreddit_name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    priority = Column(Integer, default=1)
    
    display_name = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    subscribers = Column(Integer, default=0)
    rules = Column(JSON, nullable=True)
    posting_guidelines = Column(Text, nullable=True)
    allowed_post_types = Column(JSON, nullable=True)
    is_analyzed = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class PostSuggestion(Base):
    __tablename__ = "post_suggestions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subreddit = Column(String, nullable=False)
    
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    post_type = Column(String, default="text")
    
    strategy = Column(String, nullable=True)
    reasoning = Column(Text, nullable=True)
    
    is_used = Column(Boolean, default=False)
    used_in_conversation_id = Column(Integer, ForeignKey("conversation_trees.id"), nullable=True)
    
    karma_received = Column(Integer, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ConversationTree(Base):
    __tablename__ = "conversation_trees"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    subreddit = Column(String, nullable=False)
    reddit_post_id = Column(String, nullable=True)
    reddit_post_url = Column(String, nullable=True)
    
    title = Column(String, nullable=False)
    
    status = Column(String, default="draft")
    
    total_karma = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ConversationNode(Base):
    __tablename__ = "conversation_nodes"
    
    id = Column(Integer, primary_key=True, index=True)
    tree_id = Column(Integer, ForeignKey("conversation_trees.id"), nullable=False)
    parent_node_id = Column(Integer, ForeignKey("conversation_nodes.id"), nullable=True)
    
    node_type = Column(String, nullable=False)
    depth = Column(Integer, default=0)
    
    content = Column(Text, nullable=False)
    author = Column(String, nullable=True)
    
    reddit_comment_id = Column(String, nullable=True)
    reddit_url = Column(String, nullable=True)
    
    suggested_responses = Column(JSON, nullable=True)
    selected_response_id = Column(Integer, ForeignKey("conversation_nodes.id"), nullable=True)
    
    is_posted = Column(Boolean, default=False)
    posted_at = Column(DateTime(timezone=True), nullable=True)
    
    karma = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
