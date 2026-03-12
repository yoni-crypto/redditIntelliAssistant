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
    
    def fetch_subreddit_rules(self, subreddit_name: str) -> List[Dict[str, Any]]:
        """Fetch subreddit rules"""
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            rules = []
            for rule in subreddit.rules():
                rules.append({
                    "short_name": rule.short_name,
                    "description": rule.description[:500] if rule.description else "",
                    "violation_reason": getattr(rule, 'violation_reason', None)
                })
            return rules
        except Exception as e:
            print(f"Error fetching rules: {e}")
            return []
    
    def analyze_subreddit(self, subreddit_name: str) -> Dict[str, Any]:
        """Comprehensive subreddit analysis"""
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            
            hot_posts = []
            for post in subreddit.hot(limit=5):
                hot_posts.append({
                    "id": post.id,
                    "title": post.title,
                    "score": post.score,
                    "num_comments": post.num_comments,
                    "author": str(post.author) if post.author else "[deleted]",
                    "created_utc": datetime.fromtimestamp(post.created_utc).isoformat(),
                    "url": f"https://reddit.com{post.permalink}"
                })
            
            rules = []
            try:
                for rule in subreddit.rules()[:10]:
                    rules.append({
                        "short_name": rule.short_name,
                        "description": rule.description[:300] if rule.description else ""
                    })
            except:
                pass
            
            return {
                "display_name": subreddit.display_name,
                "title": subreddit.title,
                "description": subreddit.public_description[:1000] if subreddit.public_description else "",
                "subscribers": subreddit.subscribers,
                "active_users": subreddit.accounts_active if hasattr(subreddit, 'accounts_active') else 0,
                "rules": rules,
                "hot_posts": hot_posts,
                "over18": subreddit.over18,
                "submission_type": getattr(subreddit, 'submission_type', 'any'),
                "is_analyzed": True
            }
        except Exception as e:
            print(f"Error analyzing subreddit: {e}")
            return {
                "display_name": subreddit_name,
                "description": "",
                "subscribers": 0,
                "rules": [],
                "hot_posts": [],
                "is_analyzed": False,
                "error": str(e)
            }
    
    def fetch_trending_posts(self, subreddit_name: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Fetch trending/hot posts from a subreddit"""
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            posts = []
            
            for post in subreddit.hot(limit=limit):
                posts.append({
                    "id": post.id,
                    "title": post.title,
                    "selftext": post.selftext[:500] if post.selftext else "",
                    "score": post.score,
                    "upvote_ratio": post.upvote_ratio,
                    "num_comments": post.num_comments,
                    "author": str(post.author) if post.author else "[deleted]",
                    "created_utc": datetime.fromtimestamp(post.created_utc).isoformat(),
                    "url": f"https://reddit.com{post.permalink}",
                    "is_video": post.is_video,
                    "link_flair_text": post.link_flair_text
                })
            
            return posts
        except Exception as e:
            print(f"Error fetching trending posts: {e}")
            return []
    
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


reddit_adapter = RedditAdapter()
