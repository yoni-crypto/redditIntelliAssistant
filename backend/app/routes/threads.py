from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import ThreadCache, SubredditCache, SavedThread
from app.services import reddit_adapter, context_engine
from app.schemas import ThreadFetchRequest, ThreadResponse, ThreadContextResponse, SaveThreadRequest
from datetime import datetime, timedelta
from typing import List

router = APIRouter(prefix="/api/threads", tags=["Threads"])


@router.post("/fetch", response_model=ThreadResponse)
def fetch_thread(request: ThreadFetchRequest, db: Session = Depends(get_db)):
    """Fetch Reddit thread by URL and cache it"""
    try:
        # Fetch from Reddit
        submission = reddit_adapter.fetch_submission(request.url)
        
        # Check if already cached
        cached_thread = db.query(ThreadCache).filter(
            ThreadCache.thread_id == submission['id']
        ).first()
        
        if cached_thread:
            # Update cache if older than 1 hour
            if datetime.utcnow() - cached_thread.fetched_at > timedelta(hours=1):
                cached_thread.score = submission['score']
                cached_thread.comment_count = submission['num_comments']
                cached_thread.fetched_at = datetime.utcnow()
                db.commit()
                db.refresh(cached_thread)
            return cached_thread
        
        # Get or create subreddit cache
        subreddit_cache = db.query(SubredditCache).filter(
            SubredditCache.subreddit_name == submission['subreddit']
        ).first()
        
        if not subreddit_cache:
            subreddit_info = reddit_adapter.fetch_subreddit_info(submission['subreddit'])
            subreddit_cache = SubredditCache(
                subreddit_name=submission['subreddit'],
                last_fetched=datetime.utcnow(),
                metadata=subreddit_info
            )
            db.add(subreddit_cache)
            db.commit()
            db.refresh(subreddit_cache)
        
        # Create thread cache
        thread = ThreadCache(
            subreddit_id=subreddit_cache.id,
            thread_id=submission['id'],
            title=submission['title'],
            content=submission['selftext'],
            author=submission['author'],
            score=submission['score'],
            comment_count=submission['num_comments'],
            created_at=submission['created_utc'],
            raw_json=submission
        )
        db.add(thread)
        db.commit()
        db.refresh(thread)
        
        return thread
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch thread: {str(e)}")


@router.get("/{thread_id}", response_model=ThreadResponse)
def get_thread(thread_id: int, db: Session = Depends(get_db)):
    """Get cached thread by ID"""
    thread = db.query(ThreadCache).filter(ThreadCache.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    return thread


@router.get("/{thread_id}/context", response_model=ThreadContextResponse)
def get_thread_context(thread_id: int, db: Session = Depends(get_db)):
    """Analyze thread context"""
    thread = db.query(ThreadCache).filter(ThreadCache.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    try:
        # Fetch comments from Reddit
        comments = reddit_adapter.fetch_comments(thread.thread_id, limit=50)
        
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
        return context
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to analyze context: {str(e)}")


@router.post("/{thread_id}/save")
def save_thread(
    thread_id: int,
    request: SaveThreadRequest,
    user_id: int = Query(...),
    db: Session = Depends(get_db)
):
    """Save thread for later"""
    thread = db.query(ThreadCache).filter(ThreadCache.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    # Check if already saved
    existing = db.query(SavedThread).filter(
        SavedThread.user_id == user_id,
        SavedThread.thread_id == thread_id
    ).first()
    
    if existing:
        existing.notes = request.notes
        db.commit()
        return {"message": "Thread updated"}
    
    saved = SavedThread(
        user_id=user_id,
        thread_id=thread_id,
        notes=request.notes
    )
    db.add(saved)
    db.commit()
    
    return {"message": "Thread saved successfully"}


@router.get("/saved/list", response_model=List[ThreadResponse])
def get_saved_threads(user_id: int = Query(...), db: Session = Depends(get_db)):
    """Get user's saved threads"""
    saved = db.query(SavedThread).filter(
        SavedThread.user_id == user_id
    ).order_by(SavedThread.created_at.desc()).all()
    
    threads = [db.query(ThreadCache).filter(ThreadCache.id == s.thread_id).first() for s in saved]
    return [t for t in threads if t]  # Filter out None values
