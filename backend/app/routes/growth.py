from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import GrowthProfile, DailyTask, SubredditRecommendation, ThreadCache, SubredditCache
from app.schemas import (
    GrowthProfileResponse, 
    GrowthProfileUpdateRequest,
    DailyTaskResponse, 
    CompleteTaskRequest,
    SubredditRecommendationResponse,
    GrowthStatsResponse
)
from app.routes.auth import get_current_user_id
from app.services import response_engine
from datetime import datetime, timedelta
from typing import List, Optional
import random

router = APIRouter(prefix="/api/growth", tags=["Growth Guide"])


BEGINNER_SUBREDDITS = [
    {"name": "AskReddit", "category": "Discussion", "description": "Ask and answer questions"},
    {"name": "CasualConversation", "category": "Discussion", "description": "Casual friendly conversations"},
    {"name": "NoStupidQuestions", "category": "Discussion", "description": "No question is too simple"},
    {"name": "NewToReddit", "category": "Help", "description": "Learn how Reddit works"},
    {"name": "explainlikeimfive", "category": "Learning", "description": "Simple explanations"},
    {"name": "todayilearned", "category": "Learning", "description": "Share interesting facts"},
    {"name": "FreeKarma4U", "category": "Karma", "description": "Get initial karma"},
    {"name": "FreeKarma4All", "category": "Karma", "description": "Get initial karma"},
]

TASK_TEMPLATES = {
    "lurking": [
        {"type": "browse", "title": "Browse r/{subreddit}", "description": "Spend 10 minutes browsing posts and upvoting content you like", "difficulty": 1, "karma": 5},
        {"type": "upvote", "title": "Upvote 5 posts", "description": "Find posts you genuinely like and upvote them", "difficulty": 1, "karma": 5},
        {"type": "subscribe", "title": "Subscribe to r/{subreddit}", "description": "Join this community to see their posts in your feed", "difficulty": 1, "karma": 5},
        {"type": "read_rules", "title": "Read community rules", "description": "Visit r/{subreddit} and read their rules - this prevents accidental bans", "difficulty": 1, "karma": 10},
    ],
    "warming": [
        {"type": "comment", "title": "Leave a helpful comment", "description": "Find a post in r/{subreddit} and leave a genuine comment", "difficulty": 2, "karma": 15},
        {"type": "reply", "title": "Reply to someone's comment", "description": "Find an interesting comment and start a conversation", "difficulty": 2, "karma": 15},
        {"type": "thank", "title": "Thank someone", "description": "Find a helpful post or comment and thank the author", "difficulty": 1, "karma": 10},
        {"type": "answer", "title": "Answer a question", "description": "Find a question in r/{subreddit} that you can answer", "difficulty": 2, "karma": 20},
    ],
    "building": [
        {"type": "comment", "title": "Leave 2 meaningful comments", "description": "Find posts to engage with meaningfully", "difficulty": 2, "karma": 20},
        {"type": "discuss", "title": "Join a discussion", "description": "Find an active thread in r/{subreddit} and participate", "difficulty": 2, "karma": 20},
        {"type": "share_experience", "title": "Share your experience", "description": "Find a post asking for experiences and share yours", "difficulty": 3, "karma": 25},
    ],
    "growing": [
        {"type": "post", "title": "Create your first post", "description": "Post something valuable to r/{subreddit}", "difficulty": 3, "karma": 30},
        {"type": "quality_comment", "title": "Write a detailed comment", "description": "Write a thoughtful, detailed comment (100+ words)", "difficulty": 3, "karma": 25},
        {"type": "help", "title": "Help a new user", "description": "Find someone asking for help and assist them", "difficulty": 2, "karma": 20},
    ],
    "established": [
        {"type": "contribute", "title": "Contribute to the community", "description": "Make a valuable contribution to r/{subreddit}", "difficulty": 3, "karma": 30},
        {"type": "engage", "title": "Engage with trending content", "description": "Participate in hot discussions", "difficulty": 2, "karma": 25},
        {"type": "share", "title": "Share valuable content", "description": "Post something the community will appreciate", "difficulty": 3, "karma": 35},
    ],
}

PHASE_THRESHOLDS = {
    "lurking": {"min_days": 0, "min_karma": 0},
    "warming": {"min_days": 3, "min_karma": 10},
    "building": {"min_days": 7, "min_karma": 50},
    "growing": {"min_days": 14, "min_karma": 150},
    "established": {"min_days": 30, "min_karma": 500},
}

TIER_THRESHOLDS = {
    1: {"min_karma": 0, "daily_limit": 5},
    2: {"min_karma": 100, "daily_limit": 8},
    3: {"min_karma": 500, "daily_limit": 12},
    4: {"min_karma": 1000, "daily_limit": 15},
    5: {"min_karma": 5000, "daily_limit": 20},
}


def get_or_create_profile(user_id: int, db: Session) -> GrowthProfile:
    profile = db.query(GrowthProfile).filter(GrowthProfile.user_id == user_id).first()
    if not profile:
        profile = GrowthProfile(user_id=user_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def determine_phase(days: int, karma: int) -> str:
    phases = list(PHASE_THRESHOLDS.items())
    current_phase = "lurking"
    for phase, threshold in phases:
        if days >= threshold["min_days"] or karma >= threshold["min_karma"]:
            current_phase = phase
    return current_phase


def determine_tier(karma: int) -> int:
    tiers = list(TIER_THRESHOLDS.items())
    current_tier = 1
    for tier, threshold in tiers:
        if karma >= threshold["min_karma"]:
            current_tier = tier
    return current_tier


def get_risk_level(tasks_today: int, account_age: int) -> str:
    if account_age < 3 and tasks_today > 5:
        return "high"
    elif account_age < 7 and tasks_today > 8:
        return "medium"
    elif tasks_today > 15:
        return "medium"
    return "low"


@router.get("/profile", response_model=GrowthProfileResponse)
def get_growth_profile(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = get_or_create_profile(user_id, db)
    
    profile.current_tier = determine_tier(profile.current_karma)
    profile.current_phase = determine_phase(profile.account_age_days, profile.current_karma)
    db.commit()
    
    return profile


@router.patch("/profile", response_model=GrowthProfileResponse)
def update_growth_profile(
    request: GrowthProfileUpdateRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = get_or_create_profile(user_id, db)
    
    update_data = request.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(profile, key, value)
    
    profile.current_tier = determine_tier(profile.current_karma)
    profile.current_phase = determine_phase(profile.account_age_days, profile.current_karma)
    
    db.commit()
    db.refresh(profile)
    
    return profile


@router.get("/stats", response_model=GrowthStatsResponse)
def get_growth_stats(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = get_or_create_profile(user_id, db)
    
    current_tier = determine_tier(profile.current_karma)
    tier_thresholds = TIER_THRESHOLDS.get(current_tier + 1, {"min_karma": profile.current_karma + 1000})
    karma_needed = max(0, tier_thresholds["min_karma"] - profile.current_karma)
    daily_limit = TIER_THRESHOLDS.get(current_tier, {"daily_limit": 5})["daily_limit"]
    
    return GrowthStatsResponse(
        current_karma=profile.current_karma,
        account_age_days=profile.account_age_days,
        current_tier=current_tier,
        current_phase=profile.current_phase,
        tasks_completed_today=profile.tasks_completed_today,
        total_tasks_completed=profile.total_tasks_completed,
        current_streak=profile.current_streak,
        best_streak=profile.best_streak,
        karma_needed_next_tier=karma_needed,
        next_tier=min(current_tier + 1, 5),
        risk_level=get_risk_level(profile.tasks_completed_today, profile.account_age_days),
        daily_limit=daily_limit
    )


@router.get("/tasks", response_model=List[DailyTaskResponse])
def get_daily_tasks(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = get_or_create_profile(user_id, db)
    
    today = datetime.utcnow().date()
    existing_tasks = db.query(DailyTask).filter(
        DailyTask.user_id == user_id,
        DailyTask.task_date >= datetime.combine(today, datetime.min.time())
    ).all()
    
    if existing_tasks:
        return existing_tasks
    
    if profile.tasks_completed_today >= TIER_THRESHOLDS.get(profile.current_tier, {"daily_limit": 5})["daily_limit"]:
        return []
    
    phase = profile.current_phase
    templates = TASK_TEMPLATES.get(phase, TASK_TEMPLATES["lurking"])
    
    selected_subs = random.sample(BEGINNER_SUBREDDITS, min(3, len(BEGINNER_SUBREDDITS)))
    num_tasks = min(3, TIER_THRESHOLDS.get(profile.current_tier, {"daily_limit": 5})["daily_limit"])
    
    tasks = []
    for i in range(num_tasks):
        template = random.choice(templates)
        sub = random.choice(selected_subs)
        
        task = DailyTask(
            user_id=user_id,
            task_type=template["type"],
            title=template["title"].format(subreddit=sub["name"]),
            description=template["description"],
            subreddit=sub["name"],
            difficulty=template["difficulty"],
            expected_karma=template["karma"]
        )
        
        if template["type"] in ["comment", "reply", "answer", "discuss"]:
            cached_threads = db.query(ThreadCache).join(SubredditCache).filter(
                SubredditCache.subreddit_name == sub["name"]
            ).limit(5).all()
            
            if cached_threads:
                thread = random.choice(cached_threads)
                task.thread_id = thread.thread_id
                task.thread_url = f"https://reddit.com/r/{sub['name']}/comments/{thread.thread_id}"
                
                try:
                    context = {"dominant_tone": "casual", "main_topics": []}
                    suggestions = response_engine.generate_suggestions(
                        {"title": thread.title, "selftext": thread.content or "", "subreddit": sub["name"]},
                        context,
                        [],
                        "supportive"
                    )
                    if suggestions:
                        task.suggested_reply = suggestions[0]["text"]
                        task.strategy = "supportive"
                except:
                    pass
        
        db.add(task)
        tasks.append(task)
    
    db.commit()
    for task in tasks:
        db.refresh(task)
    
    return tasks


@router.post("/tasks/{task_id}/complete", response_model=DailyTaskResponse)
def complete_task(
    task_id: int,
    request: CompleteTaskRequest = None,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    task = db.query(DailyTask).filter(
        DailyTask.id == task_id,
        DailyTask.user_id == user_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if task.is_completed:
        raise HTTPException(status_code=400, detail="Task already completed")
    
    task.is_completed = True
    task.completed_at = datetime.utcnow()
    
    if request and request.karma_earned is not None:
        task.karma_earned = request.karma_earned
    
    profile = get_or_create_profile(user_id, db)
    profile.tasks_completed_today += 1
    profile.total_tasks_completed += 1
    
    if request and request.karma_earned is not None:
        profile.current_karma += request.karma_earned
    
    today = datetime.utcnow().date()
    if profile.last_task_date:
        last_date = profile.last_task_date.date()
        if last_date == today - timedelta(days=1):
            profile.current_streak += 1
        elif last_date != today:
            profile.current_streak = 1
    else:
        profile.current_streak = 1
    
    profile.best_streak = max(profile.best_streak, profile.current_streak)
    profile.last_task_date = datetime.utcnow()
    
    profile.current_tier = determine_tier(profile.current_karma)
    profile.current_phase = determine_phase(profile.account_age_days, profile.current_karma)
    
    db.commit()
    db.refresh(task)
    
    return task


@router.get("/subreddits", response_model=List[SubredditRecommendationResponse])
def get_subreddit_recommendations(
    tier: Optional[int] = None,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = get_or_create_profile(user_id, db)
    target_tier = tier or profile.current_tier
    
    recommendations = db.query(SubredditRecommendation).filter(
        SubredditRecommendation.tier <= target_tier
    ).all()
    
    if not recommendations:
        recommendations = []
        for sub in BEGINNER_SUBREDDITS:
            rec = SubredditRecommendation(
                subreddit_name=sub["name"],
                tier=1,
                category=sub["category"],
                description=sub["description"],
                is_beginner_friendly=True,
                has_low_restrictions=True
            )
            recommendations.append(rec)
    
    return recommendations


@router.get("/checklist")
def get_setup_checklist(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = get_or_create_profile(user_id, db)
    
    return {
        "email_verified": profile.is_email_verified,
        "has_avatar": profile.has_avatar,
        "has_bio": profile.has_bio,
        "setup_complete": profile.setup_complete,
        "items": [
            {"id": "email", "title": "Verify your email", "description": "Go to Reddit settings and verify your email address", "completed": profile.is_email_verified, "important": True},
            {"id": "avatar", "title": "Set a profile picture", "description": "Add an avatar to make your account look more legitimate", "completed": profile.has_avatar, "important": False},
            {"id": "bio", "title": "Write a bio", "description": "Add a short bio to your profile", "completed": profile.has_bio, "important": False},
            {"id": "subscribe", "title": "Subscribe to beginner subreddits", "description": "Join 3-5 beginner-friendly communities", "completed": profile.setup_complete, "important": True},
            {"id": "read_rules", "title": "Read Reddit rules", "description": "Familiarize yourself with Reddit's content policy", "completed": False, "important": True},
        ]
    }
