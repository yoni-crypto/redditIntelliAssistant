#!/usr/bin/env python3
"""
Import Reddit posts from JSON file to database
Usage: python import_reddit_json.py <json_file>
"""

import json
import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.append(str(Path(__file__).parent))

from app.db.session import SessionLocal
from app.models import SubredditCache, ThreadCache


def import_json_to_db(json_file_path: str):
    """Import Reddit posts from JSON file to database"""
    
    # Read JSON file
    with open(json_file_path, 'r') as f:
        data = json.load(f)
    
    if not data.get('success'):
        print("Error: JSON indicates unsuccessful response")
        return
    
    posts = data.get('posts', [])
    after = data.get('after')
    
    print(f"Found {len(posts)} posts to import")
    print(f"After parameter: {after}")
    
    db = SessionLocal()
    try:
        imported_count = 0
        skipped_count = 0
        
        for post in posts:
            # Extract post data
            post_id = post.get('id')
            subreddit_name = post.get('subreddit')
            
            if not post_id or not subreddit_name:
                continue
            
            # Check if already exists
            existing = db.query(ThreadCache).filter(
                ThreadCache.thread_id == post_id
            ).first()
            
            if existing:
                skipped_count += 1
                continue
            
            # Get or create subreddit cache
            subreddit_cache = db.query(SubredditCache).filter(
                SubredditCache.subreddit_name == subreddit_name
            ).first()
            
            if not subreddit_cache:
                subreddit_cache = SubredditCache(
                    subreddit_name=subreddit_name,
                    last_fetched=datetime.utcnow(),
                    subreddit_metadata={
                        'name': subreddit_name,
                        'source': 'json_import'
                    }
                )
                db.add(subreddit_cache)
                db.commit()
                db.refresh(subreddit_cache)
            
            # Create thread cache
            created_utc = post.get('created_utc')
            created_at = datetime.fromtimestamp(created_utc) if created_utc else datetime.utcnow()
            
            thread = ThreadCache(
                subreddit_id=subreddit_cache.id,
                thread_id=post_id,
                title=post.get('title', ''),
                content=post.get('selftext', ''),
                author=post.get('author'),
                score=post.get('score', 0),
                comment_count=post.get('num_comments', 0),
                created_at=created_at,
                raw_json=post
            )
            db.add(thread)
            imported_count += 1
        
        db.commit()
        print(f"\nImport complete!")
        print(f"Imported: {imported_count} posts")
        print(f"Skipped (already exists): {skipped_count} posts")
        print(f"After parameter for next page: {after}")
        
    except Exception as e:
        db.rollback()
        print(f"Error during import: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python import_reddit_json.py <json_file>")
        sys.exit(1)
    
    json_file = sys.argv[1]
    import_json_to_db(json_file)
