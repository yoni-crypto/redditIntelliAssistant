from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User, RedditAccount
from app.services import reddit_adapter
from app.config import settings
import secrets
from datetime import datetime, timedelta

router = APIRouter(prefix="/auth/reddit", tags=["Authentication"])


@router.get("/login")
def reddit_login():
    """Redirect to Reddit OAuth authorization"""
    state = secrets.token_urlsafe(32)
    auth_url = reddit_adapter.get_auth_url(state)
    
    return {
        "auth_url": auth_url,
        "state": state,
        "message": "Redirect user to auth_url"
    }


@router.get("/callback")
def reddit_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db)
):
    """Handle Reddit OAuth callback"""
    try:
        # Exchange code for refresh token
        refresh_token = reddit_adapter.exchange_code_for_token(code)
        
        # Set refresh token and get user info
        reddit_adapter.set_refresh_token(refresh_token)
        user_info = reddit_adapter.get_current_user()
        
        # Create or update user
        user = db.query(User).filter(User.username == user_info['username']).first()
        if not user:
            user = User(username=user_info['username'])
            db.add(user)
            db.commit()
            db.refresh(user)
        
        # Create or update Reddit account
        reddit_account = db.query(RedditAccount).filter(
            RedditAccount.user_id == user.id
        ).first()
        
        if reddit_account:
            reddit_account.refresh_token = refresh_token
            reddit_account.token_expiry = datetime.utcnow() + timedelta(days=365)
        else:
            reddit_account = RedditAccount(
                user_id=user.id,
                reddit_username=user_info['username'],
                refresh_token=refresh_token,
                token_expiry=datetime.utcnow() + timedelta(days=365)
            )
            db.add(reddit_account)
        
        db.commit()
        
        return {
            "message": "Authentication successful",
            "user_id": user.id,
            "username": user.username,
            "redirect_to": f"{settings.frontend_url}/dashboard"
        }
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")


@router.get("/me")
def get_current_user(user_id: int = Query(...), db: Session = Depends(get_db)):
    """Get current authenticated user info"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    reddit_account = db.query(RedditAccount).filter(
        RedditAccount.user_id == user_id
    ).first()
    
    return {
        "id": user.id,
        "username": user.username,
        "reddit_username": reddit_account.reddit_username if reddit_account else None,
        "created_at": user.created_at
    }


@router.post("/logout")
def logout(user_id: int, db: Session = Depends(get_db)):
    """Logout user (clear tokens)"""
    reddit_account = db.query(RedditAccount).filter(
        RedditAccount.user_id == user_id
    ).first()
    
    if reddit_account:
        reddit_account.oauth_token = None
        reddit_account.refresh_token = None
        db.commit()
    
    return {"message": "Logged out successfully"}
