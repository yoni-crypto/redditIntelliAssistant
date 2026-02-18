import praw
from typing import Optional, Dict, Any, List
from datetime import datetime
from app.config import settings


class RedditAdapter:
    """Wrapper for Reddit API using PRAW"""
    
    def __init__(self):
        self.reddit = praw.Reddit(
            client_id=settings.reddit_client_id,
            client_secret=settings.reddit_client_secret,
            user_agent=settings.reddit_user_agent,
            redirect_uri=settings.reddit_redirect_uri
        )
    
    def get_auth_url(self, state: str) -> str:
        """Generate OAuth2 authorization URL"""
        return self.reddit.auth.url(
            scopes=['identity', 'read', 'history'],
            state=state,
            duration='permanent'
        )
    
    def exchange_code_for_token(self, code: str) -> str:
        """Exchange authorization code for refresh token"""
        return self.reddit.auth.authorize(code)
    
    def set_refresh_token(self, refresh_token: str):
        """Set refresh token for authenticated requests"""
        self.reddit = praw.Reddit(
            client_id=settings.reddit_client_id,
            client_secret=settings.reddit_client_secret,
            user_agent=settings.reddit_user_agent,
            refresh_token=refresh_token
        )
    
    def get_current_user(self) -> Dict[str, Any]:
        """Get authenticated user info"""
        user = self.reddit.user.me()
        return {
            "username": user.name,
            "id": user.id,
            "created_utc": datetime.fromtimestamp(user.created_utc)
        }
    
    def fetch_submission(self, url: str) -> Dict[str, Any]:
        """Fetch Reddit submission by URL"""
        submission = self.reddit.submission(url=url)
        
        return {
            "id": submission.id,
            "title": submission.title,
            "selftext": submission.selftext,
            "author": str(submission.author) if submission.author else "[deleted]",
            "subreddit": str(submission.subreddit),
            "score": submission.score,
            "upvote_ratio": submission.upvote_ratio,
            "num_comments": submission.num_comments,
            "created_utc": datetime.fromtimestamp(submission.created_utc),
            "url": submission.url,
            "permalink": submission.permalink
        }
    
    def fetch_comments(self, submission_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Fetch top comments from a submission"""
        submission = self.reddit.submission(id=submission_id)
        submission.comment_sort = 'top'
        submission.comments.replace_more(limit=0)
        
        comments = []
        for comment in submission.comments.list()[:limit]:
            if hasattr(comment, 'body'):
                comments.append({
                    "id": comment.id,
                    "body": comment.body,
                    "author": str(comment.author) if comment.author else "[deleted]",
                    "score": comment.score,
                    "created_utc": datetime.fromtimestamp(comment.created_utc),
                    "is_submitter": comment.is_submitter
                })
        
        return comments
    
    def fetch_subreddit_info(self, subreddit_name: str) -> Dict[str, Any]:
        """Fetch subreddit metadata"""
        subreddit = self.reddit.subreddit(subreddit_name)
        
        return {
            "name": subreddit.display_name,
            "title": subreddit.title,
            "description": subreddit.public_description,
            "subscribers": subreddit.subscribers,
            "created_utc": datetime.fromtimestamp(subreddit.created_utc),
            "over18": subreddit.over18
        }
    
    def fetch_user_comments(self, username: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Fetch user's recent comments for performance tracking"""
        user = self.reddit.redditor(username)
        
        comments = []
        for comment in user.comments.new(limit=limit):
            comments.append({
                "id": comment.id,
                "body": comment.body,
                "score": comment.score,
                "subreddit": str(comment.subreddit),
                "created_utc": datetime.fromtimestamp(comment.created_utc),
                "permalink": comment.permalink
            })
        
        return comments


# Global instance
reddit_adapter = RedditAdapter()
