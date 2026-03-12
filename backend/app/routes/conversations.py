from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import (
    CachedSubredditPost,
    UserCommunity, 
    PostSuggestion, 
    ConversationTree, 
    ConversationNode,
    GrowthProfile
)
from app.schemas import (
    UserCommunityResponse,
    AddCommunityRequest,
    PostSuggestionResponse,
    GeneratePostSuggestionsRequest,
    ConversationTreeResponse,
    ConversationNodeResponse,
    CreateConversationRequest,
    AddReplyRequest,
    AddMyResponseRequest,
    GenerateReplySuggestionsRequest,
    MarkPostedRequest,
    CommunityDetailResponse
)
from app.routes.auth import get_current_user_id
from app.services import response_engine
from app.services.scrape_creators_adapter import scrape_creators_adapter
from app.config import settings
from datetime import datetime
from typing import List, Optional
from groq import Groq
import json
import html
import re

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


groq_client = Groq(api_key=settings.groq_api_key)
groq_model = "moonshotai/kimi-k2-instruct-0905"


def clean_text(text: str) -> str:
    """Clean HTML entities and markdown formatting from text"""
    if not text:
        return ""
    
    text = html.unescape(text)
    
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'_(.+?)_', r'\1', text)
    text = re.sub(r'~~(.+?)~~', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*[-*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    text = re.sub(r'&nbsp;', ' ', text)
    text = re.sub(r'&amp;', '&', text)
    text = re.sub(r'&lt;', '<', text)
    text = re.sub(r'&gt;', '>', text)
    text = re.sub(r'&quot;', '"', text)
    
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = text.strip()
    
    return text


def build_node_tree(nodes: List[ConversationNode], parent_id: Optional[int] = None) -> List[ConversationNodeResponse]:
    result = []
    for node in nodes:
        if node.parent_node_id == parent_id:
            children = build_node_tree(nodes, node.id)
            node_response = ConversationNodeResponse(
                id=node.id,
                tree_id=node.tree_id,
                parent_node_id=node.parent_node_id,
                node_type=node.node_type,
                depth=node.depth,
                content=node.content,
                author=node.author,
                reddit_url=node.reddit_url,
                suggested_responses=node.suggested_responses,
                is_posted=node.is_posted,
                karma=node.karma,
                created_at=node.created_at,
                children=children if children else None
            )
            result.append(node_response)
    return result


def build_conversation_context(tree_id: int, db: Session) -> str:
    nodes = db.query(ConversationNode).filter(ConversationNode.tree_id == tree_id).order_by(ConversationNode.depth, ConversationNode.id).all()
    
    if not nodes:
        return ""
    
    participants = set()
    context_lines = ["=== FULL CONVERSATION CONTEXT ==="]
    
    for node in nodes:
        indent = "│ " * node.depth + "└─" if node.depth > 0 else ""
        author = "YOU" if node.author == "me" else f"u/{node.author}"
        participants.add(node.author)
        
        if node.node_type == "post":
            context_lines.append(f"\n📌 ORIGINAL POST by {author}:")
            context_lines.append(f"   {node.content[:300]}")
            if node.karma > 0:
                context_lines.append(f"   [↑{node.karma} karma]")
        else:
            context_lines.append(f"\n{indent}💬 {author} replied:")
            context_lines.append(f"{indent}   \"{node.content[:200]}\"")
            if node.karma > 0:
                context_lines.append(f"{indent}   [↑{node.karma}]")
    
    participant_list = [p for p in participants if p != "me"]
    if participant_list:
        context_lines.append(f"\n👥 PEOPLE IN THIS CONVERSATION: {', '.join([f'u/{p}' for p in participant_list])}")
    
    total_replies = len([n for n in nodes if n.node_type != "post"])
    context_lines.append(f"📊 Total replies so far: {total_replies}")
    
    return "\n".join(context_lines)


@router.get("/communities", response_model=List[UserCommunityResponse])
def get_user_communities(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    communities = db.query(UserCommunity).filter(
        UserCommunity.user_id == user_id,
        UserCommunity.is_active == True
    ).order_by(UserCommunity.priority.desc()).all()
    
    return communities


@router.post("/communities", response_model=UserCommunityResponse)
def add_community(
    request: AddCommunityRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    existing = db.query(UserCommunity).filter(
        UserCommunity.user_id == user_id,
        UserCommunity.subreddit_name == request.subreddit_name.lower()
    ).first()
    
    if existing:
        existing.is_active = True
        existing.priority = request.priority
        if not existing.is_analyzed:
            analysis = scrape_creators_adapter.analyze_subreddit(request.subreddit_name)
            print(f"Re-analyzing existing community: is_analyzed={analysis.get('is_analyzed')}")
            
            if analysis.get("is_analyzed"):
                hot_posts = analysis.get("hot_posts", [])
                description = analysis.get("description", "")
                if hot_posts:
                    top_titles = [p.get("title", "")[:50] for p in hot_posts[:3]]
                    description = f"Trending: {', '.join(top_titles)}"
                
                existing.display_name = analysis.get("display_name", existing.subreddit_name)
                existing.description = description[:500]
                existing.is_analyzed = True
        db.commit()
        return existing
    
    analysis = scrape_creators_adapter.analyze_subreddit(request.subreddit_name)
    print(f"Analysis result for {request.subreddit_name}: is_analyzed={analysis.get('is_analyzed')}, hot_posts_count={len(analysis.get('hot_posts', []))}")
    
    if not analysis.get("is_analyzed"):
        print(f"Failed to analyze subreddit: {analysis.get('error', 'Unknown error')}")
    
    hot_posts = analysis.get("hot_posts", [])
    description = analysis.get("description", "")
    if hot_posts:
        top_titles = [p.get("title", "")[:50] for p in hot_posts[:3]]
        description = f"Trending: {', '.join(top_titles)}"
    
    rules_text = []
    for rule in analysis.get("rules", []):
        rules_text.append({
            "name": rule.get("short_name", ""),
            "description": rule.get("description", "")[:200]
        })
    
    posting_guidelines = ""
    if analysis.get("rules"):
        posting_guidelines = "Key rules: " + "; ".join([r.get("short_name", "") for r in analysis.get("rules", [])[:5]])
    
    community = UserCommunity(
        user_id=user_id,
        subreddit_name=request.subreddit_name.lower(),
        display_name=analysis.get("display_name", request.subreddit_name),
        description=description[:500],
        subscribers=analysis.get("subscribers", 0),
        rules=rules_text,
        posting_guidelines=posting_guidelines,
        allowed_post_types=["text", "link"] if analysis.get("submission_type") == "any" else [analysis.get("submission_type", "text")],
        is_analyzed=analysis.get("is_analyzed", False),
        priority=request.priority
    )
    db.add(community)
    db.commit()
    db.refresh(community)
    
    return community


@router.get("/communities/{subreddit_name}", response_model=CommunityDetailResponse)
def get_community_detail(
    subreddit_name: str,
    force_refresh: bool = False,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    community = db.query(UserCommunity).filter(
        UserCommunity.user_id == user_id,
        UserCommunity.subreddit_name == subreddit_name.lower(),
        UserCommunity.is_active == True
    ).first()
    
    if not community:
        raise HTTPException(status_code=404, detail="Community not found")
    
    cached_posts = db.query(CachedSubredditPost).filter(
        CachedSubredditPost.subreddit == subreddit_name.lower()
    ).order_by(CachedSubredditPost.score.desc()).limit(20).all()
    
    use_cache = len(cached_posts) > 0 and not force_refresh
    
    if not use_cache:
        all_posts = []
        after = None
        for _ in range(2):
            try:
                data = scrape_creators_adapter.fetch_subreddit_posts(
                    subreddit_name, 
                    timeframe="week", 
                    sort="top", 
                    after=after,
                    use_cache=True
                )
                posts = data.get("posts", [])
                all_posts.extend(posts)
                after = posts[-1].get("name", "") if posts else None
                if len(posts) < 25:
                    break
            except Exception as e:
                print(f"Error fetching posts: {e}")
                break
        
        for post in all_posts[:20]:
            existing = db.query(CachedSubredditPost).filter(
                CachedSubredditPost.reddit_post_id == post.get("id")
            ).first()
            
            if not existing:
                cached = CachedSubredditPost(
                    subreddit=subreddit_name.lower(),
                    reddit_post_id=post.get("id", ""),
                    title=post.get("title", ""),
                    content=(post.get("selftext", "") or "")[:2000],
                    author=post.get("author", "[deleted]"),
                    score=post.get("score", 0),
                    num_comments=post.get("num_comments", 0),
                    permalink=post.get("permalink", "")
                )
                db.add(cached)
        
        db.commit()
        
        cached_posts = db.query(CachedSubredditPost).filter(
            CachedSubredditPost.subreddit == subreddit_name.lower()
        ).order_by(CachedSubredditPost.score.desc()).limit(20).all()
    
    trending = []
    for post in cached_posts:
        trending.append({
            "id": post.reddit_post_id,
            "title": post.title,
            "selftext": (post.content or "")[:200],
            "score": post.score,
            "upvote_ratio": 1.0,
            "num_comments": post.num_comments,
            "author": post.author,
            "created_utc": post.cached_at.isoformat() if post.cached_at else "",
            "url": f"https://reddit.com{post.permalink}" if post.permalink else "",
            "is_video": False,
            "link_flair_text": None,
            "is_cached": True
        })
    
    user_posts = db.query(ConversationTree).filter(
        ConversationTree.user_id == user_id,
        ConversationTree.subreddit == subreddit_name.lower()
    ).order_by(ConversationTree.created_at.desc()).limit(10).all()
    
    user_posts_data = []
    for post in user_posts:
        user_posts_data.append({
            "id": post.id,
            "title": post.title,
            "status": post.status,
            "total_karma": post.total_karma,
            "created_at": post.created_at.isoformat(),
            "reddit_url": post.reddit_post_url
        })
    
    return CommunityDetailResponse(
        community=UserCommunityResponse(
            id=community.id,
            subreddit_name=community.subreddit_name,
            display_name=community.display_name,
            description=community.description,
            subscribers=community.subscribers,
            rules=community.rules,
            posting_guidelines=community.posting_guidelines,
            allowed_post_types=community.allowed_post_types,
            is_analyzed=community.is_analyzed,
            is_active=community.is_active,
            priority=community.priority,
            created_at=community.created_at
        ),
        trending_posts=trending,
        user_posts=user_posts_data,
        total_user_posts=len(user_posts_data)
    )


@router.delete("/communities/{community_id}")
def remove_community(
    community_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    community = db.query(UserCommunity).filter(
        UserCommunity.id == community_id,
        UserCommunity.user_id == user_id
    ).first()
    
    if not community:
        raise HTTPException(status_code=404, detail="Community not found")
    
    community.is_active = False
    db.commit()
    
    return {"message": "Community removed"}


@router.post("/suggestions/generate", response_model=List[PostSuggestionResponse])
def generate_post_suggestions(
    request: GeneratePostSuggestionsRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    profile = db.query(GrowthProfile).filter(GrowthProfile.user_id == user_id).first()
    tier = profile.current_tier if profile else 1
    phase = profile.current_phase if profile else "lurking"
    
    suggestions = []
    
    for subreddit_name in request.subreddits[:3]:
        community = db.query(UserCommunity).filter(
            UserCommunity.user_id == user_id,
            UserCommunity.subreddit_name == subreddit_name.lower()
        ).first()
        
        rules_context = ""
        if community and community.rules:
            rules_list = [r.get("name", "") for r in community.rules[:5] if r.get("name")]
            if rules_list:
                rules_context = f"\nCommunity Rules to Follow: {', '.join(rules_list)}"
        
        desc_context = ""
        if community and community.description:
            desc_context = f"\nCommunity Focus: {community.description[:200]}"
        
        prompt = f"""Generate {request.count} post ideas for r/{subreddit_name}.
{desc_context}{rules_context}

User tier: {tier} | Phase: {phase}
{"Beginner-friendly topics only" if tier <= 2 else "Any topic appropriate for the community"}

Create posts that:
- Match the community's focus
- Follow the rules listed above
- Are 50-150 words
- Sound natural, no AI phrases
- No emdashes

JSON format: [{{"title":"...", "content":"...", "reasoning":"..."}}]
Return ONLY JSON."""

        try:
            completion = groq_client.chat.completions.create(
                model=groq_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.8
            )
            
            response_text = completion.choices[0].message.content or "[]"
            response_text = response_text.strip()
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
            response_text = response_text.strip()
            
            posts = json.loads(response_text)
            
            for post in posts[:request.count]:
                suggestion = PostSuggestion(
                    user_id=user_id,
                    subreddit=subreddit_name,
                    title=post.get("title", ""),
                    content=post.get("content", ""),
                    reasoning=post.get("reasoning", ""),
                    strategy="engagement"
                )
                db.add(suggestion)
                suggestions.append(suggestion)
                
        except Exception as e:
            print(f"Error generating suggestions for {subreddit_name}: {e}")
            continue
    
    db.commit()
    for s in suggestions:
        db.refresh(s)
    
    return suggestions


@router.get("/suggestions", response_model=List[PostSuggestionResponse])
def get_post_suggestions(
    unused_only: bool = True,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    query = db.query(PostSuggestion).filter(PostSuggestion.user_id == user_id)
    
    if unused_only:
        query = query.filter(PostSuggestion.is_used == False)
    
    suggestions = query.order_by(PostSuggestion.created_at.desc()).limit(20).all()
    
    return suggestions


@router.post("/trees", response_model=ConversationTreeResponse)
def create_conversation_tree(
    request: CreateConversationRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    tree = ConversationTree(
        user_id=user_id,
        subreddit=request.subreddit,
        title=request.title,
        status="draft"
    )
    db.add(tree)
    db.flush()
    
    root_node = ConversationNode(
        tree_id=tree.id,
        parent_node_id=None,
        node_type="post",
        depth=0,
        content=request.content,
        author="me",
        is_posted=False
    )
    db.add(root_node)
    
    if request.post_suggestion_id:
        suggestion = db.query(PostSuggestion).filter(
            PostSuggestion.id == request.post_suggestion_id,
            PostSuggestion.user_id == user_id
        ).first()
        if suggestion:
            suggestion.is_used = True
            suggestion.used_in_conversation_id = tree.id
    
    db.commit()
    db.refresh(tree)
    db.refresh(root_node)
    
    return ConversationTreeResponse(
        id=tree.id,
        subreddit=tree.subreddit,
        reddit_post_id=tree.reddit_post_id,
        reddit_post_url=tree.reddit_post_url,
        title=tree.title,
        status=tree.status,
        total_karma=tree.total_karma,
        created_at=tree.created_at,
        root_node=ConversationNodeResponse(
            id=root_node.id,
            tree_id=root_node.tree_id,
            parent_node_id=root_node.parent_node_id,
            node_type=root_node.node_type,
            depth=root_node.depth,
            content=root_node.content,
            author=root_node.author,
            reddit_url=root_node.reddit_url,
            suggested_responses=root_node.suggested_responses,
            is_posted=root_node.is_posted,
            karma=root_node.karma,
            created_at=root_node.created_at
        )
    )


@router.get("/trees", response_model=List[ConversationTreeResponse])
def get_conversation_trees(
    status: Optional[str] = None,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    query = db.query(ConversationTree).filter(ConversationTree.user_id == user_id)
    
    if status:
        query = query.filter(ConversationTree.status == status)
    
    trees = query.order_by(ConversationTree.created_at.desc()).all()
    
    result = []
    for tree in trees:
        nodes = db.query(ConversationNode).filter(
            ConversationNode.tree_id == tree.id
        ).all()
        
        root_node = None
        if nodes:
            root = next((n for n in nodes if n.parent_node_id is None), None)
            if root:
                node_tree = build_node_tree(nodes, None)
                root_node = node_tree[0] if node_tree else None
        
        result.append(ConversationTreeResponse(
            id=tree.id,
            subreddit=tree.subreddit,
            reddit_post_id=tree.reddit_post_id,
            reddit_post_url=tree.reddit_post_url,
            title=tree.title,
            status=tree.status,
            total_karma=tree.total_karma,
            created_at=tree.created_at,
            root_node=root_node
        ))
    
    return result


@router.get("/trees/{tree_id}", response_model=ConversationTreeResponse)
def get_conversation_tree(
    tree_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    tree = db.query(ConversationTree).filter(
        ConversationTree.id == tree_id,
        ConversationTree.user_id == user_id
    ).first()
    
    if not tree:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    nodes = db.query(ConversationNode).filter(
        ConversationNode.tree_id == tree.id
    ).all()
    
    root_node = None
    if nodes:
        node_tree = build_node_tree(nodes, None)
        root_node = node_tree[0] if node_tree else None
    
    return ConversationTreeResponse(
        id=tree.id,
        subreddit=tree.subreddit,
        reddit_post_id=tree.reddit_post_id,
        reddit_post_url=tree.reddit_post_url,
        title=tree.title,
        status=tree.status,
        total_karma=tree.total_karma,
        created_at=tree.created_at,
        root_node=root_node
    )


@router.post("/nodes/mark-posted")
def mark_node_posted(
    request: MarkPostedRequest,
    node_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    node = db.query(ConversationNode).join(ConversationTree).filter(
        ConversationNode.id == node_id,
        ConversationTree.user_id == user_id
    ).first()
    
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    
    node.is_posted = True
    node.posted_at = datetime.utcnow()
    node.reddit_url = request.reddit_url
    if request.karma is not None:
        node.karma = request.karma
    
    if node.node_type == "post" and node.depth == 0:
        tree = db.query(ConversationTree).filter(ConversationTree.id == node.tree_id).first()
        if tree:
            tree.status = "active"
            if request.reddit_url:
                import re
                match = re.search(r'/comments/([a-zA-Z0-9]+)', request.reddit_url)
                if match:
                    tree.reddit_post_id = match.group(1)
                tree.reddit_post_url = request.reddit_url
    
    db.commit()
    
    return {"message": "Marked as posted"}


@router.post("/nodes/{node_id}/replies", response_model=ConversationNodeResponse)
def add_reply_received(
    node_id: int,
    request: AddReplyRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    parent = db.query(ConversationNode).join(ConversationTree).filter(
        ConversationNode.id == node_id,
        ConversationTree.user_id == user_id
    ).first()
    
    if not parent:
        raise HTTPException(status_code=404, detail="Parent node not found")
    
    reply = ConversationNode(
        tree_id=parent.tree_id,
        parent_node_id=node_id,
        node_type="reply_received",
        depth=parent.depth + 1,
        content=request.content,
        author=request.author,
        is_posted=True
    )
    
    try:
        conversation_context = build_conversation_context(parent.tree_id, db)
        
        is_new_person = request.author not in [n.author for n in db.query(ConversationNode).filter(ConversationNode.tree_id == parent.tree_id).all()]
        
        new_person_context = ""
        if is_new_person:
            new_person_context = f"""
⚠️ NOTE: u/{request.author} is NEW to this conversation! They just joined.
- Acknowledge them appropriately
- They may not know the context, so you might need to briefly fill them in OR welcome them
- Be friendly and inclusive
"""
        
        prompt = f"""You are helping a Reddit user craft replies. Generate 3 reply suggestions.

{conversation_context}

{new_person_context}

📨 LATEST REPLY from u/{request.author}:
"{request.content}"

=== YOUR TASK ===
Analyze the conversation and generate 3 appropriate replies:

1. Consider the CONVERSATION DYNAMICS:
   - Is this a debate/argument? Casual chat? Someone asking questions?
   - Who has been talking? What's their tone?
   - Is u/{request.author} agreeing, disagreeing, or asking something?

2. Match the ENERGY:
   - If people are joking around → be fun and lighthearted
   - If serious discussion → stay on topic and thoughtful
   - If someone's being rude → either de-escalate OR match their energy (your choice, vary suggestions)
   - If new person joined → welcome them OR catch them up

3. Write like a REAL REDDITOR:
   - No emdashes (--) or formal AI language
   - Use casual, natural speech
   - Can use reddit slang appropriately
   - 20-80 words per reply
   - Each suggestion should be DIFFERENT in tone/approach

4. VARIETY in suggestions:
   - One agreeable/supportive
   - One challenging/questioning (if appropriate)
   - One neutral/informative

Format as JSON array:
[{{"text": "..."}}, {{"text": "..."}}, {{"text": "..."}}]

Return ONLY the JSON array, nothing else."""

        completion = groq_client.chat.completions.create(
            model=groq_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )
        
        response_text = completion.choices[0].message.content or "[]"
        response_text = response_text.strip()
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
        response_text = response_text.strip()
        
        suggestions = json.loads(response_text)
        reply.suggested_responses = suggestions
        
    except Exception as e:
        print(f"Error generating suggestions: {e}")
        reply.suggested_responses = []
    
    db.add(reply)
    db.commit()
    db.refresh(reply)
    
    return ConversationNodeResponse(
        id=reply.id,
        tree_id=reply.tree_id,
        parent_node_id=reply.parent_node_id,
        node_type=reply.node_type,
        depth=reply.depth,
        content=reply.content,
        author=reply.author,
        reddit_url=reply.reddit_url,
        suggested_responses=reply.suggested_responses,
        is_posted=reply.is_posted,
        karma=reply.karma,
        created_at=reply.created_at
    )


@router.post("/nodes/{node_id}/responses", response_model=ConversationNodeResponse)
def add_my_response(
    node_id: int,
    request: AddMyResponseRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    parent = db.query(ConversationNode).join(ConversationTree).filter(
        ConversationNode.id == node_id,
        ConversationTree.user_id == user_id
    ).first()
    
    if not parent:
        raise HTTPException(status_code=404, detail="Parent node not found")
    
    response = ConversationNode(
        tree_id=parent.tree_id,
        parent_node_id=node_id,
        node_type="response_sent",
        depth=parent.depth + 1,
        content=request.content,
        author="me",
        is_posted=False
    )
    
    db.add(response)
    db.commit()
    db.refresh(response)
    
    return ConversationNodeResponse(
        id=response.id,
        tree_id=response.tree_id,
        parent_node_id=response.parent_node_id,
        node_type=response.node_type,
        depth=response.depth,
        content=response.content,
        author=response.author,
        reddit_url=response.reddit_url,
        suggested_responses=response.suggested_responses,
        is_posted=response.is_posted,
        karma=response.karma,
        created_at=response.created_at
    )


@router.post("/nodes/{node_id}/generate-suggestions")
def generate_reply_suggestions(
    node_id: int,
    request: GenerateReplySuggestionsRequest = None,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    node = db.query(ConversationNode).join(ConversationTree).filter(
        ConversationNode.id == node_id,
        ConversationTree.user_id == user_id
    ).first()
    
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    
    parent = None
    if node.parent_node_id:
        parent = db.query(ConversationNode).filter(
            ConversationNode.id == node.parent_node_id
        ).first()
    
    try:
        conversation_context = build_conversation_context(node.tree_id, db)
        
        refinement_context = ""
        if request and request.context:
            refinement_context = f"\n📝 USER'S REFINEMENT REQUEST: {request.context}\n"
        
        prompt = f"""You are helping a Reddit user craft replies. Generate 3 reply suggestions.

{conversation_context}
{refinement_context}

📨 YOU NEED TO REPLY TO u/{node.author} who said:
"{node.content}"

=== YOUR TASK ===
Analyze the conversation and generate 3 appropriate replies:

1. Consider the CONVERSATION DYNAMICS:
   - Is this a debate/argument? Casual chat? Someone asking questions?
   - Who has been talking? What's their tone?
   - Is u/{node.author} agreeing, disagreeing, or asking something?

2. Match the ENERGY:
   - If people are joking around → be fun and lighthearted
   - If serious discussion → stay on topic and thoughtful
   - If someone's being rude → either de-escalate OR match their energy (your choice, vary suggestions)

3. Write like a REAL REDDITOR:
   - No emdashes (--) or formal AI language
   - Use casual, natural speech
   - Can use reddit slang appropriately
   - 20-80 words per reply
   - Each suggestion should be DIFFERENT in tone/approach

4. VARIETY in suggestions:
   - One agreeable/supportive
   - One challenging/questioning (if appropriate)
   - One neutral/informative

Format as JSON array:
[{{"text": "..."}}, {{"text": "..."}}, {{"text": "..."}}]

Return ONLY the JSON array, nothing else."""

        completion = groq_client.chat.completions.create(
            model=groq_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )
        
        response_text = completion.choices[0].message.content or "[]"
        response_text = response_text.strip()
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
        response_text = response_text.strip()
        
        suggestions = json.loads(response_text)
        node.suggested_responses = suggestions
        db.commit()
        
        return {"suggestions": suggestions}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate suggestions: {str(e)}")


@router.delete("/trees/{tree_id}")
def delete_conversation_tree(
    tree_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    tree = db.query(ConversationTree).filter(
        ConversationTree.id == tree_id,
        ConversationTree.user_id == user_id
    ).first()
    
    if not tree:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    db.query(ConversationNode).filter(ConversationNode.tree_id == tree_id).delete()
    db.delete(tree)
    db.commit()
    
    return {"message": "Conversation deleted"}


@router.post("/import-thread", response_model=ConversationTreeResponse)
def import_thread_from_url(
    request: dict,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    """Import a Reddit thread with comments as a conversation tree"""
    post_url = request.get("url")
    if not post_url:
        raise HTTPException(status_code=400, detail="URL is required")
    
    permalink = post_url.replace("https://www.reddit.com", "").replace("https://reddit.com", "")
    existing_tree = db.query(ConversationTree).filter(
        ConversationTree.user_id == user_id,
        ConversationTree.reddit_post_url == post_url
    ).first()
    
    if not existing_tree:
        existing_tree = db.query(ConversationTree).filter(
            ConversationTree.user_id == user_id,
            ConversationTree.reddit_post_url.ilike(f"%{permalink}%")
        ).first()
    
    if existing_tree:
        nodes = db.query(ConversationNode).filter(
            ConversationNode.tree_id == existing_tree.id
        ).all()
        root = build_node_tree(nodes, None)
        return ConversationTreeResponse(
            id=existing_tree.id,
            subreddit=existing_tree.subreddit,
            reddit_post_id=existing_tree.reddit_post_id,
            reddit_post_url=existing_tree.reddit_post_url,
            title=existing_tree.title,
            status=existing_tree.status,
            total_karma=existing_tree.total_karma,
            created_at=existing_tree.created_at,
            root_node=root[0] if root else None
        )
    
    try:
        data = scrape_creators_adapter.fetch_post_with_comments(post_url, use_cache=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch thread: {str(e)}")
    
    post = data.get("post", {})
    comments = data.get("comments", [])
    
    if not post:
        raise HTTPException(status_code=400, detail="Post not found")
    
    tree = ConversationTree(
        user_id=user_id,
        subreddit=post.get("subreddit", ""),
        reddit_post_id=post.get("id", ""),
        reddit_post_url=post_url,
        title=post.get("title", ""),
        status="active",
        total_karma=post.get("score", 0)
    )
    db.add(tree)
    db.flush()
    
    root_node = ConversationNode(
        tree_id=tree.id,
        parent_node_id=None,
        node_type="post",
        depth=0,
        content=clean_text(post.get("selftext", "") or post.get("title", "")),
        author=post.get("author", "[unknown]"),
        reddit_url=post_url,
        is_posted=True
    )
    db.add(root_node)
    db.flush()
    
    def add_comments(comment_list, parent_id, depth):
        for comment in comment_list[:10]:
            node = ConversationNode(
                tree_id=tree.id,
                parent_node_id=parent_id,
                node_type="reply_received",
                depth=depth,
                content=clean_text(comment.get("body", "")),
                author=comment.get("author", "[deleted]"),
                reddit_url=comment.get("url", ""),
                is_posted=True
            )
            db.add(node)
            db.flush()
            
            replies = comment.get("replies", {}).get("items", [])
            if replies:
                add_comments(replies, node.id, depth + 1)
    
    add_comments(comments, root_node.id, 1)
    
    db.commit()
    db.refresh(tree)
    db.refresh(root_node)
    
    return ConversationTreeResponse(
        id=tree.id,
        subreddit=tree.subreddit,
        reddit_post_id=tree.reddit_post_id,
        reddit_post_url=tree.reddit_post_url,
        title=tree.title,
        status=tree.status,
        total_karma=tree.total_karma,
        created_at=tree.created_at,
        root_node=ConversationNodeResponse(
            id=root_node.id,
            tree_id=root_node.tree_id,
            parent_node_id=root_node.parent_node_id,
            node_type=root_node.node_type,
            depth=root_node.depth,
            content=root_node.content,
            author=root_node.author,
            reddit_url=root_node.reddit_url,
            suggested_responses=root_node.suggested_responses,
            is_posted=root_node.is_posted,
            karma=root_node.karma,
            created_at=root_node.created_at,
            children=build_node_tree(db.query(ConversationNode).filter(ConversationNode.tree_id == tree.id).all(), root_node.id)
        )
    )
