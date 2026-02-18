from typing import Dict, Any, List
import re
from collections import Counter


class ContextEngine:
    """Analyzes Reddit thread context for AI suggestion generation"""
    
    def analyze_thread(
        self,
        submission: Dict[str, Any],
        comments: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze thread context including tone, topics, and engagement"""
        
        return {
            "dominant_tone": self._analyze_tone(submission, comments),
            "engagement_pattern": self._analyze_engagement(submission, comments),
            "main_topics": self._extract_topics(submission, comments),
            "controversy_level": self._assess_controversy(submission),
            "comment_velocity": self._calculate_velocity(submission),
            "top_comment_themes": self._analyze_top_comments(comments[:10])
        }
    
    def _analyze_tone(self, submission: Dict[str, Any], comments: List[Dict[str, Any]]) -> str:
        """Detect dominant tone from title and comments"""
        text = submission['title'] + ' ' + submission.get('selftext', '')
        text += ' ' + ' '.join([c['body'] for c in comments[:20]])
        text = text.lower()
        
        # Simple keyword-based tone detection
        tones = {
            'funny': ['lol', 'lmao', 'haha', 'hilarious', 'joke', 'funny'],
            'serious': ['important', 'serious', 'critical', 'urgent', 'please'],
            'sarcastic': ['obviously', 'sure', 'yeah right', '/s'],
            'hostile': ['stupid', 'idiot', 'wrong', 'terrible', 'awful'],
            'supportive': ['thanks', 'helpful', 'appreciate', 'great', 'awesome']
        }
        
        tone_scores = {}
        for tone, keywords in tones.items():
            tone_scores[tone] = sum(text.count(kw) for kw in keywords)
        
        return max(tone_scores, key=tone_scores.get) if max(tone_scores.values()) > 0 else 'neutral'
    
    def _analyze_engagement(self, submission: Dict[str, Any], comments: List[Dict[str, Any]]) -> str:
        """Determine engagement pattern"""
        avg_comment_length = sum(len(c['body']) for c in comments) / len(comments) if comments else 0
        comment_to_score_ratio = submission['num_comments'] / max(submission['score'], 1)
        
        if avg_comment_length > 500:
            return 'long_detailed'
        elif comment_to_score_ratio > 2:
            return 'debate'
        elif avg_comment_length < 100:
            return 'short_quick'
        else:
            return 'balanced'
    
    def _extract_topics(self, submission: Dict[str, Any], comments: List[Dict[str, Any]]) -> List[str]:
        """Extract main topics using simple keyword extraction"""
        text = submission['title'] + ' ' + submission.get('selftext', '')
        text += ' ' + ' '.join([c['body'] for c in comments[:30]])
        
        # Remove common words and extract meaningful terms
        words = re.findall(r'\b[a-z]{4,}\b', text.lower())
        stop_words = {'that', 'this', 'with', 'from', 'have', 'been', 'were', 'what', 'when', 'where'}
        words = [w for w in words if w not in stop_words]
        
        # Get top 5 most common words
        word_counts = Counter(words)
        return [word for word, _ in word_counts.most_common(5)]
    
    def _assess_controversy(self, submission: Dict[str, Any]) -> str:
        """Assess controversy level based on upvote ratio"""
        ratio = submission.get('upvote_ratio', 1.0)
        
        if ratio < 0.6:
            return 'high'
        elif ratio < 0.8:
            return 'medium'
        else:
            return 'low'
    
    def _calculate_velocity(self, submission: Dict[str, Any]) -> str:
        """Calculate comment velocity (comments per hour)"""
        # Simplified - would need current time in real implementation
        comments_per_score = submission['num_comments'] / max(submission['score'], 1)
        
        if comments_per_score > 3:
            return 'high'
        elif comments_per_score > 1:
            return 'medium'
        else:
            return 'low'
    
    def _analyze_top_comments(self, top_comments: List[Dict[str, Any]]) -> List[str]:
        """Extract themes from top comments"""
        if not top_comments:
            return []
        
        themes = []
        for comment in top_comments[:5]:
            body = comment['body'][:100]  # First 100 chars
            if len(body) > 20:
                themes.append(body)
        
        return themes
    
    def generate_context_summary(self, analysis: Dict[str, Any]) -> str:
        """Generate human-readable context summary"""
        return f"""
Thread Context:
- Tone: {analysis['dominant_tone']}
- Engagement: {analysis['engagement_pattern']}
- Controversy: {analysis['controversy_level']}
- Main Topics: {', '.join(analysis['main_topics'])}
- Comment Velocity: {analysis['comment_velocity']}
        """.strip()


# Global instance
context_engine = ContextEngine()
