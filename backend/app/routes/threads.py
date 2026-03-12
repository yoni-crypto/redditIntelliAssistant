from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import ThreadCache, SubredditCache, SavedThread, GenerationLog
from app.services import reddit_adapter, context_engine, scrape_creators_adapter
from app.schemas import ThreadFetchRequest, ThreadResponse, ThreadContextResponse, SaveThreadRequest
from app.routes.auth import get_current_user_id
from datetime import datetime, timedelta
from typing import List, Optional
import re

router = APIRouter(prefix="/api/threads", tags=["Threads"])


def extract_post_id_from_url(url: str) -> Optional[str]:
    """Extract Reddit post ID from URL"""
    # Patterns:
    # https://www.reddit.com/r/AskReddit/comments/1r7uzl8/...
    # https://reddit.com/r/AskReddit/comments/1r7uzl8/...
    patterns = [
        r'/comments/([a-zA-Z0-9]+)/',
        r'/r/\w+/comments/([a-zA-Z0-9]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def extract_subreddit_from_url(url: str) -> Optional[str]:
    """Extract subreddit name from URL"""
    pattern = r'/r/(\w+)/'
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    return None


@router.post("/fetch")
def fetch_thread(request: ThreadFetchRequest, db: Session = Depends(get_db)):
    """
    Fetch Reddit thread by URL and cache it
    Works with cached posts from subreddit browsing (no Reddit OAuth needed)
    """
    try:
        # Extract post ID from URL
        post_id = extract_post_id_from_url(request.url)
        subreddit_name = extract_subreddit_from_url(request.url)
        
        if not post_id:
            raise HTTPException(
                status_code=400, 
                detail={
                    "message": "Invalid URL format",
                    "error": "Could not extract post ID from URL",
                    "provided_url": request.url,
                    "expected_format": "https://www.reddit.com/r/SUBREDDIT/comments/POST_ID/...",
                    "examples": [
                        "https://www.reddit.com/r/AskReddit/comments/1r7uzl8/what_is_a_smell/",
                        "https://reddit.com/r/technology/comments/abc123/some_post_title/"
                    ],
                    "note": "You provided a subreddit URL. Please provide a specific post URL instead."
                }
            )
        
        # Check if already cached
        cached_thread = db.query(ThreadCache).filter(
            ThreadCache.thread_id == post_id
        ).first()
        
        if cached_thread:
            # Get analysis for the thread
            try:
                comments = reddit_adapter.fetch_comments(cached_thread.thread_id, limit=50)
            except:
                comments = []
            
            submission_dict = {
                'title': cached_thread.title,
                'selftext': cached_thread.content or '',
                'score': cached_thread.score,
                'num_comments': cached_thread.comment_count,
                'upvote_ratio': cached_thread.raw_json.get('upvote_ratio', 1.0) if cached_thread.raw_json else 1.0,
                'subreddit': cached_thread.subreddit.subreddit_name if cached_thread.subreddit else subreddit_name
            }
            
            analysis = context_engine.analyze_thread(submission_dict, comments)
            
            thread_data = {
                "id": cached_thread.id,
                "thread_id": cached_thread.thread_id,
                "title": cached_thread.title,
                "content": cached_thread.content,
                "author": cached_thread.author,
                "subreddit": cached_thread.subreddit.subreddit_name if cached_thread.subreddit else subreddit_name,
                "score": cached_thread.score,
                "comment_count": cached_thread.comment_count,
                "created_at": cached_thread.created_at.isoformat() if cached_thread.created_at else None,
                "fetched_at": cached_thread.fetched_at.isoformat() if cached_thread.fetched_at else None,
                "source": "cache"
            }
            
            return {
                "thread": thread_data,
                "analysis": analysis
            }
        
        # Post not cached - we need to fetch it
        # Try Reddit adapter first (requires OAuth)
        try:
            submission = reddit_adapter.fetch_submission(request.url)
            
            # Get or create subreddit cache
            subreddit_cache = db.query(SubredditCache).filter(
                SubredditCache.subreddit_name == submission['subreddit']
            ).first()
            
            if not subreddit_cache:
                subreddit_info = reddit_adapter.fetch_subreddit_info(submission['subreddit'])
                subreddit_cache = SubredditCache(
                    subreddit_name=submission['subreddit'],
                    last_fetched=datetime.utcnow(),
                    subreddit_metadata=subreddit_info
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
            
            # Get analysis for the new thread
            comments = reddit_adapter.fetch_comments(thread.thread_id, limit=50)
            submission_dict = {
                'title': thread.title,
                'selftext': thread.content or '',
                'score': thread.score,
                'num_comments': thread.comment_count,
                'upvote_ratio': submission.get('upvote_ratio', 1.0),
                'subreddit': submission['subreddit']
            }
            analysis = context_engine.analyze_thread(submission_dict, comments)
            
            thread_data = {
                "id": thread.id,
                "thread_id": thread.thread_id,
                "title": thread.title,
                "content": thread.content,
                "author": thread.author,
                "subreddit": submission['subreddit'],
                "score": thread.score,
                "comment_count": thread.comment_count,
                "created_at": thread.created_at.isoformat() if thread.created_at else None,
                "fetched_at": thread.fetched_at.isoformat() if thread.fetched_at else None,
                "source": "reddit_api"
            }
            
            return {
                "thread": thread_data,
                "analysis": analysis
            }
            
        except Exception as reddit_error:
            # Reddit API failed (probably no OAuth)
            # Return helpful error message
            raise HTTPException(
                status_code=404,
                detail={
                    "message": "Post not found in cache and Reddit API unavailable",
                    "post_id": post_id,
                    "subreddit": subreddit_name,
                    "suggestion": f"Please browse /r/{subreddit_name} first using the subreddit browser to cache posts, then try again.",
                    "error": str(reddit_error)
                }
            )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch thread: {str(e)}")


@router.get("/saved/list")
@router.get("/saved")
def get_saved_threads(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """Get user's saved threads"""
    saved = db.query(SavedThread).filter(
        SavedThread.user_id == user_id
    ).order_by(SavedThread.created_at.desc()).all()
    
    threads = []
    for s in saved:
        thread = db.query(ThreadCache).filter(ThreadCache.id == s.thread_id).first()
        if thread:
            thread_data = {
                "id": thread.id,
                "thread_id": thread.thread_id,
                "title": thread.title,
                "content": thread.content,
                "author": thread.author,
                "subreddit": thread.subreddit.subreddit_name if thread.subreddit else None,
                "score": thread.score,
                "comment_count": thread.comment_count,
                "created_at": thread.created_at.isoformat() if thread.created_at else None,
                "saved_id": s.id,
                "saved_notes": s.notes,
                "saved_at": s.created_at.isoformat() if s.created_at else None
            }
            threads.append(thread_data)
    
    return threads


@router.delete("/saved/{saved_id}")
def delete_saved_thread(
    saved_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Delete a saved thread"""
    saved = db.query(SavedThread).filter(
        SavedThread.id == saved_id,
        SavedThread.user_id == user_id
    ).first()
    
    if not saved:
        raise HTTPException(status_code=404, detail="Saved thread not found")
    
    db.delete(saved)
    db.commit()
    
    return {"message": "Saved thread deleted"}


@router.get("/{thread_id}")
def get_thread(thread_id: int, db: Session = Depends(get_db)):
    """Get cached thread by ID"""
    thread = db.query(ThreadCache).filter(ThreadCache.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    return {
        "id": thread.id,
        "thread_id": thread.thread_id,
        "title": thread.title,
        "content": thread.content,
        "author": thread.author,
        "subreddit": thread.subreddit.subreddit_name if thread.subreddit else None,
        "score": thread.score,
        "comment_count": thread.comment_count,
        "created_at": thread.created_at.isoformat() if thread.created_at else None,
        "fetched_at": thread.fetched_at.isoformat() if thread.fetched_at else None
    }


@router.get("/{thread_id}/context")
def get_thread_context(thread_id: int, db: Session = Depends(get_db)):
    """Analyze thread context using AI"""
    thread = db.query(ThreadCache).filter(ThreadCache.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    try:
        # Try to fetch comments from Reddit (requires OAuth)
        comments = []
        try:
            comments = reddit_adapter.fetch_comments(thread.thread_id, limit=50)
        except:
            # No Reddit OAuth - continue without comments
            pass
        
        # Analyze context (works even without comments)
        submission_dict = {
            'title': thread.title,
            'selftext': thread.content or '',
            'score': thread.score,
            'num_comments': thread.comment_count,
            'upvote_ratio': thread.raw_json.get('upvote_ratio', 1.0) if thread.raw_json else 1.0,
            'subreddit': thread.subreddit.subreddit_name if thread.subreddit else ''
        }
        
        context = context_engine.analyze_thread(submission_dict, comments)
        return context
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to analyze context: {str(e)}")


@router.post("/{thread_id}/save")
def save_thread(
    thread_id: int,
    request: SaveThreadRequest,
    user_id: int = Depends(get_current_user_id),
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


