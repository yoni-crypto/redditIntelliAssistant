from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User, RedditAccount
from app.services import reddit_adapter
from app.config import settings
import secrets
from datetime import datetime, timedelta

router = APIRouter(prefix="/auth/reddit", tags=["Authentication"])

# Simple session dependency to get current user from cookie
def get_current_user_id(request: Request, db: Session = Depends(get_db)) -> int:
    """Get current user ID from session cookie, or use test user for development"""
    user_id = request.cookies.get("user_id")
    
    if user_id:
        # Verify user exists
        user = db.query(User).filter(User.id == int(user_id)).first()
        if user:
            return int(user_id)
    
    # For development/testing without Reddit OAuth - use or create test user
    test_user = db.query(User).filter(User.username == "test_user").first()
    if not test_user:
        test_user = User(username="test_user")
        db.add(test_user)
        db.commit()
        db.refresh(test_user)
    
    return test_user.id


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
    response: Response,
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
        
        # Set session cookie
        response.set_cookie(
            key="user_id",
            value=str(user.id),
            httponly=True,
            secure=False,  # Set to True in production with HTTPS
            samesite="lax",
            max_age=365 * 24 * 60 * 60  # 1 year
        )
        
        return {
            "message": "Authentication successful",
            "user_id": user.id,
            "username": user.username,
            "redirect_to": f"{settings.frontend_url}/dashboard"
        }
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")


@router.get("/me")
def get_current_user(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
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
def logout(
    response: Response,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Logout user (clear tokens)"""
    reddit_account = db.query(RedditAccount).filter(
        RedditAccount.user_id == user_id
    ).first()
    
    if reddit_account:
        reddit_account.oauth_token = None
        reddit_account.refresh_token = None
        db.commit()
    
    # Clear session cookie
    response.delete_cookie(key="user_id")
    
    return {"message": "Logged out successfully"}
