from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import ThreadCache, GenerationLog, PerformanceMetrics
from app.services import reddit_adapter, context_engine, response_engine
from app.schemas import (
    ReplyGenerateRequest,
    ReplyGenerateResponse,
    ReplySuggestion,
    ReplyUpdateRequest,
    ReplyMarkUsedRequest,
    ReplyRefineRequest,
    ReplyRefineResponse
)
from app.routes.auth import get_current_user_id
from typing import List, Optional

router = APIRouter(prefix="/api/replies", tags=["Replies"])


@router.post("/generate", response_model=ReplyGenerateResponse)
def generate_replies(
    request: ReplyGenerateRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Generate reply suggestions using AI"""
    # Get thread
    thread = db.query(ThreadCache).filter(ThreadCache.id == request.thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    try:
        # Try to fetch comments from Reddit (requires OAuth)
        comments = []
        try:
            comments = reddit_adapter.fetch_comments(thread.thread_id, limit=50)
        except Exception:
            # No Reddit OAuth - continue without comments
            pass
        
        # Analyze context
        submission_dict = {
            'title': thread.title,
            'selftext': thread.content or '',
            'score': thread.score,
            'num_comments': thread.comment_count,
            'upvote_ratio': thread.raw_json.get('upvote_ratio', 1.0) if thread.raw_json else 1.0,
            'subreddit': thread.raw_json.get('subreddit', '') if thread.raw_json else ''
        }
        context = context_engine.analyze_thread(submission_dict, comments)
        
        # Generate suggestions for each strategy
        all_suggestions = []
        for strategy in request.strategies:
            suggestions = response_engine.generate_suggestions(
                submission_dict,
                context,
                comments[:10],
                strategy
            )
            
            # Save to database
            for suggestion in suggestions:
                gen_log = GenerationLog(
                    user_id=user_id,
                    thread_id=thread.id,
                    strategy=strategy,
                    generated_text=suggestion['text']
                )
                db.add(gen_log)
                all_suggestions.append(suggestion)
        
        db.commit()
        
        return ReplyGenerateResponse(
            thread_id=thread.id,
            suggestions=all_suggestions
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to generate replies: {str(e)}")


@router.get("/history")
def get_reply_history(
    user_id: int = Depends(get_current_user_id),
    thread_id: Optional[int] = Query(None),
    limit: int = Query(100),
    db: Session = Depends(get_db)
):
    """Get past generated suggestions for a thread or all suggestions for user"""
    query = db.query(GenerationLog).filter(GenerationLog.user_id == user_id)
    
    if thread_id:
        query = query.filter(GenerationLog.thread_id == thread_id)
    
    logs = query.order_by(GenerationLog.created_at.desc()).limit(limit).all()
    
    results = []
    for log in logs:
        thread = db.query(ThreadCache).filter(ThreadCache.id == log.thread_id).first()
        results.append({
            "id": log.id,
            "strategy": log.strategy,
            "generated_text": log.generated_text,
            "edited_text": log.edited_text,
            "was_used": log.was_used,
            "user_rating": log.user_rating,
            "created_at": log.created_at,
            "thread_id": log.thread_id,
            "reddit_post_id": thread.thread_id if thread else None,
            "subreddit": thread.subreddit.subreddit_name if thread and thread.subreddit else None
        })
    
    return results


@router.patch("/{reply_id}")
def update_reply(
    reply_id: int,
    request: ReplyUpdateRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Update reply with edits or rating"""
    log = db.query(GenerationLog).filter(
        GenerationLog.id == reply_id,
        GenerationLog.user_id == user_id
    ).first()
    
    if not log:
        raise HTTPException(status_code=404, detail="Reply not found")
    
    if request.edited_text is not None:
        log.edited_text = request.edited_text
    
    if request.rating is not None:
        if request.rating < 1 or request.rating > 5:
            raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")
        log.user_rating = request.rating
    
    db.commit()
    
    return {"message": "Reply updated successfully"}


@router.post("/{reply_id}/mark-used")
def mark_reply_used(
    reply_id: int,
    request: ReplyMarkUsedRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Mark reply as used and link to Reddit comment"""
    log = db.query(GenerationLog).filter(
        GenerationLog.id == reply_id,
        GenerationLog.user_id == user_id
    ).first()
    
    if not log:
        raise HTTPException(status_code=404, detail="Reply not found")
    
    log.was_used = True
    
    # Create performance metrics entry
    metrics = PerformanceMetrics(
        generation_log_id=log.id,
        reddit_comment_id=request.reddit_comment_id
    )
    db.add(metrics)
    db.commit()
    
    return {
        "message": "Reply marked as used",
        "metrics_id": metrics.id
    }


@router.get("/{reply_id}/performance")
def get_reply_performance(
    reply_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Get performance metrics for a used reply"""
    log = db.query(GenerationLog).filter(
        GenerationLog.id == reply_id,
        GenerationLog.user_id == user_id
    ).first()
    
    if not log:
        raise HTTPException(status_code=404, detail="Reply not found")
    
    metrics = db.query(PerformanceMetrics).filter(
        PerformanceMetrics.generation_log_id == reply_id
    ).first()
    
    if not metrics:
        return {"message": "No performance data yet"}
    
    return {
        "reddit_comment_id": metrics.reddit_comment_id,
        "upvotes": metrics.upvotes,
        "downvotes": metrics.downvotes,
        "reply_count": metrics.reply_count,
        "user_feedback": metrics.user_feedback,
        "updated_at": metrics.updated_at
    }


@router.post("/refine", response_model=ReplyRefineResponse)
def refine_reply(
    request: ReplyRefineRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Refine a specific suggestion based on user feedback"""
    # Get thread
    thread = db.query(ThreadCache).filter(ThreadCache.id == request.thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    try:
        # Try to fetch comments from Reddit (requires OAuth)
        comments = []
        try:
            comments = reddit_adapter.fetch_comments(thread.thread_id, limit=50)
        except Exception:
            # No Reddit OAuth - continue without comments
            pass
        
        # Analyze context
        submission_dict = {
            'title': thread.title,
            'selftext': thread.content or '',
            'score': thread.score,
            'num_comments': thread.comment_count,
            'upvote_ratio': thread.raw_json.get('upvote_ratio', 1.0) if thread.raw_json else 1.0,
            'subreddit': thread.raw_json.get('subreddit', '') if thread.raw_json else ''
        }
        context = context_engine.analyze_thread(submission_dict, comments)
        
        # Refine the suggestion
        refined = response_engine.refine_suggestion(
            submission_dict,
            context,
            request.original_suggestion,
            request.strategy,
            request.refine_request
        )
        
        return ReplyRefineResponse(
            strategy=refined['strategy'],
            text=refined['text'],
            confidence=refined['confidence']
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to refine suggestion: {str(e)}")
