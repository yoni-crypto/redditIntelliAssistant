import os
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime

class ScrapeCreatorsAdapter:
    """Adapter for scrapecreators.com API (fallback Reddit API)"""
    
    def __init__(self):
        self.api_key = os.getenv('SCRAPECREATORS_API_KEY', 'CI8j5ANWMSSZ99fhEO1v1Q1kmJx1')
        self.base_url = "https://api.scrapecreators.com/v1"
        self.headers = {
            "x-api-key": self.api_key
        }
        self._cache = {}
    
    def fetch_subreddit_posts(
        self, 
        subreddit: str, 
        timeframe: str = "day",
        sort: str = "top",
        after: Optional[str] = None,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """Fetch posts from a subreddit"""
        cache_key = f"{subreddit}_{timeframe}_{sort}"
        
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        url = f"{self.base_url}/reddit/subreddit"
        params = {
            "subreddit": subreddit,
            "timeframe": timeframe,
            "sort": sort
        }
        if after:
            params["after"] = after
        
        response = requests.get(url, headers=self.headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        self._cache[cache_key] = data
        return data
    
    def fetch_post_with_comments(
        self, 
        post_url: str,
        cursor: Optional[str] = None,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """Fetch a post with its comments (paginated)"""
        cache_key = f"post_{post_url}_{cursor or 'initial'}"
        
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        url = f"{self.base_url}/reddit/post/comments"
        params = {"url": post_url}
        if cursor:
            params["cursor"] = cursor
        
        response = requests.get(url, headers=self.headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        self._cache[cache_key] = data
        return data
    
    def fetch_all_comments(self, post_url: str, max_pages: int = 5) -> Dict[str, Any]:
        """Fetch post with ALL comments (handles pagination) - uses multiple API calls"""
        result = self.fetch_post_with_comments(post_url, use_cache=True)
        
        all_comments = result.get("comments", [])
        page = 1
        
        while page < max_pages:
            for comment in result.get("comments", []):
                more = self._check_for_more_replies(comment)
                while more and more.get("has_more") and page < max_pages:
                    more_data = self.fetch_post_with_comments(post_url, cursor=more.get("cursor"), use_cache=True)
                    if more_data.get("comments"):
                        more["items"].extend(more_data["comments"])
                        more["has_more"] = more_data.get("comments", [{}])[0].get("replies", {}).get("more", {}).get("has_more", False)
                        more["cursor"] = more_data.get("comments", [{}])[0].get("replies", {}).get("more", {}).get("cursor")
                    page += 1
                    more = self._check_for_more_replies(comment)
            break
        
        return result
    
    def _check_for_more_replies(self, comment: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Recursively check for more replies in a comment tree"""
        replies = comment.get("replies", {})
        if replies.get("more", {}).get("has_more"):
            return replies.get("more")
        for reply in replies.get("items", []):
            result = self._check_for_more_replies(reply)
            if result:
                return result
        return None
    
    def analyze_subreddit(self, subreddit: str) -> Dict[str, Any]:
        """Analyze a subreddit using ONE API call"""
        try:
            data = self.fetch_subreddit_posts(subreddit, timeframe="week", sort="top", use_cache=True)
            
            posts = data.get("posts", [])
            
            if not posts:
                return {
                    "display_name": subreddit,
                    "description": f"Subreddit: r/{subreddit}",
                    "subscribers": 0,
                    "rules": [],
                    "hot_posts": [],
                    "is_analyzed": False,
                    "error": "No posts found"
                }
            
            hot_posts = []
            for post in posts[:5]:
                hot_posts.append({
                    "id": post.get("id", ""),
                    "title": post.get("title", ""),
                    "score": post.get("score", 0),
                    "num_comments": post.get("num_comments", 0),
                    "author": post.get("author", "[deleted]"),
                    "created_utc": datetime.fromtimestamp(post.get("created_utc", 0)).isoformat(),
                    "url": f"https://reddit.com{post.get('permalink', '')}"
                })
            
            return {
                "display_name": subreddit,
                "description": f"Subreddit: r/{subreddit}",
                "subscribers": 0,
                "rules": [],
                "hot_posts": hot_posts,
                "submission_type": "any",
                "is_analyzed": True
            }
        except Exception as e:
            print(f"Error analyzing subreddit: {e}")
            return {
                "display_name": subreddit,
                "description": "",
                "subscribers": 0,
                "rules": [],
                "hot_posts": [],
                "is_analyzed": False,
                "error": str(e)
            }
    
    def fetch_post_by_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a specific post by ID"""
        return None
    
    def normalize_post(self, post: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize scrapecreators format to match our internal format"""
        return {
            "id": post.get("id", ""),
            "thread_id": post.get("name", "").replace("t3_", ""),
            "title": post.get("title", ""),
            "content": post.get("selftext", ""),
            "author": post.get("author", "[deleted]"),
            "subreddit": post.get("subreddit", ""),
            "score": post.get("score", 0),
            "upvote_ratio": post.get("upvote_ratio", 1.0),
            "num_comments": post.get("num_comments", 0),
            "created_utc": datetime.fromtimestamp(post.get("created_utc", 0)),
            "url": post.get("url", ""),
            "permalink": post.get("permalink", ""),
            "over_18": post.get("over_18", False),
            "is_video": post.get("is_video", False),
            "thumbnail": post.get("thumbnail", ""),
            "link_flair_text": post.get("link_flair_text", ""),
        }
    
    def fetch_comments_for_post(self, post_id: str) -> List[Dict[str, Any]]:
        """Fetch comments for a post - not supported"""
        return []

scrape_creators_adapter = ScrapeCreatorsAdapter()
