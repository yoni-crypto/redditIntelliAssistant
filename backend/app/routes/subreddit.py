from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import ThreadCache, SubredditCache
from app.services import scrape_creators_adapter, context_engine
from app.routes.auth import get_current_user_id
from datetime import datetime
from typing import List, Optional

router = APIRouter(prefix="/api/subreddit", tags=["Subreddit"])


@router.get("/{subreddit_name}/posts")
def get_subreddit_posts(
    subreddit_name: str,
    timeframe: str = Query("day", regex="^(day|week|month|year|all)$"),
    sort: str = Query("top", regex="^(top|hot|new|rising)$"),
    after: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Get posts from a subreddit using ScrapeCreators API
    CAREFUL: Uses 1 credit per request! You only have 100 credits total.
    """
    try:
        # Fetch from ScrapeCreators API
        response = scrape_creators_adapter.fetch_subreddit_posts(
            subreddit=subreddit_name,
            timeframe=timeframe,
            sort=sort,
            after=after
        )
        
        # Get or create subreddit cache
        subreddit_cache = db.query(SubredditCache).filter(
            SubredditCache.subreddit_name == subreddit_name
        ).first()
        
        if not subreddit_cache:
            subreddit_cache = SubredditCache(
                subreddit_name=subreddit_name,
                last_fetched=datetime.utcnow(),
                subreddit_metadata={
                    "name": subreddit_name,
                    "source": "scrapecreators"
                }
            )
            db.add(subreddit_cache)
            db.commit()
            db.refresh(subreddit_cache)
        else:
            subreddit_cache.last_fetched = datetime.utcnow()
            db.commit()
        
        # Process and cache posts
        posts = []
        for post_data in response.get("posts", []):
            normalized = scrape_creators_adapter.normalize_post(post_data)
            
            # Check if already cached
            cached = db.query(ThreadCache).filter(
                ThreadCache.thread_id == normalized["thread_id"]
            ).first()
            
            if not cached:
                cached = ThreadCache(
                    subreddit_id=subreddit_cache.id,
                    thread_id=normalized["thread_id"],
                    title=normalized["title"],
                    content=normalized["content"],
                    author=normalized["author"],
                    score=normalized["score"],
                    comment_count=normalized["num_comments"],
                    created_at=normalized["created_utc"],
                    raw_json=post_data
                )
                db.add(cached)
                db.commit()
                db.refresh(cached)
            
            posts.append({
                "id": cached.id,
                "thread_id": cached.thread_id,
                "title": cached.title,
                "content": cached.content,
                "author": cached.author,
                "subreddit": subreddit_name,
                "score": cached.score,
                "comment_count": cached.comment_count,
                "created_at": cached.created_at,
                "upvote_ratio": normalized.get("upvote_ratio", 1.0),
                "over_18": normalized.get("over_18", False),
                "permalink": normalized.get("permalink", "")
            })
        
        return {
            "success": response.get("success", True),
            "credits_remaining": response.get("credits_remaining", 0),
            "subreddit": subreddit_name,
            "posts": posts,
            "after": response.get("after")
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=400, 
            detail=f"Failed to fetch subreddit posts: {str(e)}"
        )


@router.get("/{subreddit_name}/insights")
def get_subreddit_insights(
    subreddit_name: str,
    db: Session = Depends(get_db)
):
    """
    Get insights about a subreddit based on cached posts
    """
    subreddit = db.query(SubredditCache).filter(
        SubredditCache.subreddit_name == subreddit_name
    ).first()
    
    if not subreddit:
        raise HTTPException(status_code=404, detail="Subreddit not found")
    
    # Get recent posts
    posts = db.query(ThreadCache).filter(
        ThreadCache.subreddit_id == subreddit.id
    ).order_by(ThreadCache.created_at.desc()).limit(100).all()
    
    if not posts:
        return {
            "subreddit": subreddit_name,
            "message": "No posts cached yet. Use /posts endpoint to fetch.",
            "post_count": 0
        }
    
    # Calculate basic stats
    avg_score = sum(p.score for p in posts) / len(posts)
    avg_comments = sum(p.comment_count for p in posts) / len(posts)
    
    # Extract common words from titles
    all_titles = " ".join([p.title for p in posts]).lower()
    words = [w for w in all_titles.split() if len(w) > 4]
    word_freq = {}
    for word in words:
        word_freq[word] = word_freq.get(word, 0) + 1
    
    top_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]
    
    return {
        "subreddit": subreddit_name,
        "post_count": len(posts),
        "avg_score": round(avg_score, 2),
        "avg_comments": round(avg_comments, 2),
        "top_words": [w[0] for w in top_words],
        "last_updated": subreddit.last_fetched
    }


@router.post("/{subreddit_name}/analyze-post")
def analyze_subreddit_post(
    subreddit_name: str,
    post_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """
    Analyze a specific post from subreddit and generate suggestions
    Uses AI context analysis
    """
    post = db.query(ThreadCache).filter(
        ThreadCache.id == post_id,
        ThreadCache.subreddit.has(subreddit_name=subreddit_name)
    ).first()
    
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    # Create submission dict for context analysis
    submission_dict = {
        'title': post.title,
        'selftext': post.content or '',
        'score': post.score,
        'num_comments': post.comment_count,
        'upvote_ratio': post.raw_json.get('upvote_ratio', 1.0) if post.raw_json else 1.0,
        'subreddit': subreddit_name
    }
    
    # Analyze context (without comments since API doesn't provide them)
    comments = []  # Empty since scrapecreators doesn't provide comments
    context = context_engine.analyze_thread(submission_dict, comments)
    
    return {
        "post": {
            "id": post.id,
            "title": post.title,
            "content": post.content,
            "author": post.author,
            "score": post.score,
            "comment_count": post.comment_count
        },
        "analysis": context
    }


@router.get("/cached/all")
def get_all_cached_threads(
    limit: int = Query(50),
    offset: int = Query(0),
    subreddit: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Get all cached threads from database
    """
    query = db.query(ThreadCache).join(SubredditCache)
    
    if subreddit:
        query = query.filter(SubredditCache.subreddit_name == subreddit)
    
    total = query.count()
    threads = query.order_by(ThreadCache.created_at.desc()).offset(offset).limit(limit).all()
    
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "threads": [
            {
                "id": t.id,
                "thread_id": t.thread_id,
                "title": t.title,
                "content": t.content,
                "author": t.author,
                "subreddit": t.subreddit.subreddit_name if t.subreddit else None,
                "score": t.score,
                "comment_count": t.comment_count,
                "created_at": t.created_at.isoformat() if t.created_at else None,
                "permalink": t.raw_json.get("permalink", "") if t.raw_json else "",
                "url": f"https://reddit.com{t.raw_json.get('permalink', '')}" if t.raw_json else None
            }
            for t in threads
        ]
    }


@router.get("/cached/subreddits")
def get_cached_subreddits(db: Session = Depends(get_db)):
    """
    Get list of all cached subreddits
    """
    subreddits = db.query(SubredditCache).all()
    
    return {
        "subreddits": [
            {
                "id": s.id,
                "name": s.subreddit_name,
                "last_fetched": s.last_fetched.isoformat() if s.last_fetched else None,
                "post_count": db.query(ThreadCache).filter(ThreadCache.subreddit_id == s.id).count()
            }
            for s in subreddits
        ]
    }
