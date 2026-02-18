import google.generativeai as genai
from typing import Dict, Any, List
from app.config import settings


class ResponseEngine:
    """Generates reply suggestions using Google Gemini AI"""
    
    def __init__(self):
        genai.configure(api_key=settings.gemini_api_key)
        self.model = genai.GenerativeModel('gemini-1.5-flash')
    
    def generate_suggestions(
        self,
        submission: Dict[str, Any],
        context: Dict[str, Any],
        top_comments: List[Dict[str, Any]],
        strategy: str = 'informative'
    ) -> List[Dict[str, Any]]:
        """Generate reply suggestions based on strategy"""
        
        prompt = self._build_prompt(submission, context, top_comments, strategy)
        
        try:
            response = self.model.generate_content(prompt)
            suggestions = self._parse_response(response.text)
            
            return [
                {
                    "strategy": strategy,
                    "text": suggestion,
                    "confidence": 0.8  # Placeholder - could implement actual scoring
                }
                for suggestion in suggestions
            ]
        except Exception as e:
            return [{
                "strategy": strategy,
                "text": f"Error generating suggestion: {str(e)}",
                "confidence": 0.0
            }]
    
    def _build_prompt(
        self,
        submission: Dict[str, Any],
        context: Dict[str, Any],
        top_comments: List[Dict[str, Any]],
        strategy: str
    ) -> str:
        """Build prompt for Gemini based on strategy"""
        
        strategy_guidelines = {
            'informative': 'Provide valuable information, cite facts, be helpful and educational',
            'funny': 'Use witty Reddit-style humor, be clever but not cringe, match the thread tone',
            'contrarian': 'Offer a respectful alternative perspective, be thoughtful and well-reasoned',
            'supportive': 'Be empathetic, encouraging, and positive while being genuine'
        }
        
        top_comments_text = '\n'.join([
            f"- {c['body'][:200]}... (Score: {c['score']})"
            for c in top_comments[:5]
        ])
        
        prompt = f"""Generate a Reddit comment SUGGESTION for this thread using the "{strategy}" strategy.

Thread Title: {submission['title']}
Subreddit: r/{submission['subreddit']}
Thread Content: {submission.get('selftext', 'N/A')[:500]}

Context Analysis:
- Dominant Tone: {context['dominant_tone']}
- Engagement Pattern: {context['engagement_pattern']}
- Controversy Level: {context['controversy_level']}
- Main Topics: {', '.join(context['main_topics'])}

Top Comments:
{top_comments_text}

Strategy: {strategy}
Guidelines: {strategy_guidelines.get(strategy, 'Be helpful and relevant')}

Requirements:
- 50-200 words
- Natural, human-like tone
- Match the thread's tone and style
- No toxicity or spam
- This is a SUGGESTION - the user will review and manually post

Generate 3 different variations, separated by "---"
"""
        return prompt
    
    def _parse_response(self, response_text: str) -> List[str]:
        """Parse Gemini response into individual suggestions"""
        # Split by separator
        suggestions = response_text.split('---')
        
        # Clean up suggestions
        suggestions = [s.strip() for s in suggestions if s.strip()]
        
        # If no separator found, return as single suggestion
        if len(suggestions) == 0:
            suggestions = [response_text.strip()]
        
        # Limit to 3 suggestions
        return suggestions[:3]
    
    def validate_suggestion(self, text: str) -> Dict[str, Any]:
        """Validate suggestion quality"""
        word_count = len(text.split())
        
        issues = []
        if word_count < 10:
            issues.append("Too short")
        if word_count > 300:
            issues.append("Too long")
        
        # Simple toxicity check (basic keywords)
        toxic_keywords = ['stupid', 'idiot', 'moron', 'kill yourself']
        if any(kw in text.lower() for kw in toxic_keywords):
            issues.append("Potentially toxic content")
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "word_count": word_count
        }


# Global instance
response_engine = ResponseEngine()
