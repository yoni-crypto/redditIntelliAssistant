from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, cast, Date, Integer
from app.db import get_db
from app.models import GenerationLog, PerformanceMetrics, ThreadCache
from app.routes.auth import get_current_user_id
from datetime import datetime, timedelta
from typing import List

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_dashboard_stats(
    user_id: int = Depends(get_current_user_id),
    period: str = Query("month", regex="^(week|month|year)$"),
    db: Session = Depends(get_db)
):
    """Get dashboard statistics"""
    # Calculate date range
    now = datetime.utcnow()
    if period == "week":
        start_date = now - timedelta(days=7)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:  # year
        start_date = now - timedelta(days=365)
    
    # Total suggestions generated
    total_suggestions = db.query(func.count(GenerationLog.id)).filter(
        GenerationLog.user_id == user_id,
        GenerationLog.created_at >= start_date
    ).scalar()
    
    # Suggestions actually used
    suggestions_used = db.query(func.count(GenerationLog.id)).filter(
        GenerationLog.user_id == user_id,
        GenerationLog.was_used == True,
        GenerationLog.created_at >= start_date
    ).scalar()
    
    # Average rating
    avg_rating = db.query(func.avg(GenerationLog.user_rating)).filter(
        GenerationLog.user_id == user_id,
        GenerationLog.user_rating.isnot(None),
        GenerationLog.created_at >= start_date
    ).scalar()
    
    # Total karma from used suggestions
    total_karma = db.query(func.sum(PerformanceMetrics.upvotes)).join(
        GenerationLog
    ).filter(
        GenerationLog.user_id == user_id,
        GenerationLog.created_at >= start_date
    ).scalar() or 0
    
    return {
        "total_suggestions": total_suggestions or 0,
        "suggestions_used": suggestions_used or 0,
        "avg_rating": float(avg_rating) if avg_rating else None,
        "total_karma": total_karma
    }


@router.get("/karma-history")
def get_karma_history(
    user_id: int = Depends(get_current_user_id),
    period: str = Query("month", regex="^(week|month|year)$"),
    db: Session = Depends(get_db)
):
    """Get karma over time"""
    now = datetime.utcnow()
    if period == "week":
        start_date = now - timedelta(days=7)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:
        start_date = now - timedelta(days=365)
    
    # Get performance metrics with timestamps
    metrics = db.query(
        PerformanceMetrics.created_at,
        PerformanceMetrics.upvotes,
        PerformanceMetrics.downvotes
    ).join(GenerationLog).filter(
        GenerationLog.user_id == user_id,
        PerformanceMetrics.created_at >= start_date
    ).order_by(PerformanceMetrics.created_at).all()
    
    return [
        {
            "date": m.created_at.isoformat(),
            "upvotes": m.upvotes,
            "downvotes": m.downvotes,
            "net_karma": m.upvotes - m.downvotes
        }
        for m in metrics
    ]


@router.get("/top-posts")
def get_top_posts(
    user_id: int = Depends(get_current_user_id),
    limit: int = Query(10),
    db: Session = Depends(get_db)
):
    """Get best performing posts"""
    top_metrics = db.query(
        PerformanceMetrics,
        GenerationLog,
        ThreadCache
    ).join(
        GenerationLog, PerformanceMetrics.generation_log_id == GenerationLog.id
    ).join(
        ThreadCache, GenerationLog.thread_id == ThreadCache.id
    ).filter(
        GenerationLog.user_id == user_id
    ).order_by(
        desc(PerformanceMetrics.upvotes)
    ).limit(limit).all()
    
    return [
        {
            "thread_title": thread.title,
            "thread_id": thread.id,
            "strategy": log.strategy,
            "upvotes": metrics.upvotes,
            "downvotes": metrics.downvotes,
            "reply_count": metrics.reply_count,
            "reddit_comment_id": metrics.reddit_comment_id,
            "created_at": metrics.created_at
        }
        for metrics, log, thread in top_metrics
    ]


@router.get("/strategy-performance")
def get_strategy_performance(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Get success rate by strategy"""
    strategies = db.query(
        GenerationLog.strategy,
        func.count(GenerationLog.id).label('total'),
        func.sum(func.cast(GenerationLog.was_used, Integer)).label('used'),
        func.avg(GenerationLog.user_rating).label('avg_rating')
    ).filter(
        GenerationLog.user_id == user_id
    ).group_by(
        GenerationLog.strategy
    ).all()
    
    return [
        {
            "strategy": s.strategy,
            "total_generated": s.total,
            "times_used": s.used or 0,
            "usage_rate": (s.used or 0) / s.total if s.total > 0 else 0,
            "avg_rating": float(s.avg_rating) if s.avg_rating else None
        }
        for s in strategies
    ]


@router.get("/suggestions-timeline")
def get_suggestions_timeline(
    user_id: int = Depends(get_current_user_id),
    period: str = Query("month", regex="^(week|month|year)$"),
    db: Session = Depends(get_db)
):
    """Get suggestions generated over time for charts"""
    now = datetime.utcnow()
    if period == "week":
        start_date = now - timedelta(days=7)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:
        start_date = now - timedelta(days=365)
    
    # Group by date and strategy
    timeline = db.query(
        cast(GenerationLog.created_at, Date).label('date'),
        GenerationLog.strategy,
        func.count(GenerationLog.id).label('count')
    ).filter(
        GenerationLog.user_id == user_id,
        GenerationLog.created_at >= start_date
    ).group_by(
        cast(GenerationLog.created_at, Date),
        GenerationLog.strategy
    ).order_by(
        cast(GenerationLog.created_at, Date)
    ).all()
    
    return [
        {
            "date": row.date.isoformat(),
            "strategy": row.strategy,
            "count": row.count
        }
        for row in timeline
    ]


@router.get("/recent-activity")
def get_recent_activity(
    user_id: int = Depends(get_current_user_id),
    limit: int = Query(20),
    db: Session = Depends(get_db)
):
    """Get recent suggestions and activity"""
    recent = db.query(
        GenerationLog,
        ThreadCache
    ).join(
        ThreadCache, GenerationLog.thread_id == ThreadCache.id
    ).filter(
        GenerationLog.user_id == user_id
    ).order_by(
        desc(GenerationLog.created_at)
    ).limit(limit).all()
    
    return [
        {
            "id": log.id,
            "thread_title": thread.title,
            "thread_id": thread.id,
            "strategy": log.strategy,
            "was_used": log.was_used,
            "user_rating": log.user_rating,
            "created_at": log.created_at
        }
        for log, thread in recent
    ]
