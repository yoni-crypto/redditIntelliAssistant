from groq import Groq
from typing import Dict, Any, List
from app.config import settings


class ResponseEngine:
    """Generates reply suggestions using Groq AI (primary) with Gemini fallback"""
    
    def __init__(self):
        self.client = Groq(api_key=settings.groq_api_key)
        self.model = "moonshotai/kimi-k2-instruct-0905"
    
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
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.6,
                max_completion_tokens=4096,
                top_p=1,
                stream=False,
                stop=None
            )
            
            response_text = completion.choices[0].message.content or ""
            suggestions = self._parse_response(response_text)
            
            return [
                {
                    "strategy": strategy,
                    "text": suggestion,
                    "confidence": 0.8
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
        """Build prompt for AI based on strategy"""
        
        strategy_guidelines = {
            'informative': 'Provide valuable information, cite facts, be helpful and educational',
            'funny': 'Use witty Reddit-style humor, be clever but not cringe, match the thread tone',
            'contrarian': 'Offer a respectful alternative perspective, be thoughtful and well-reasoned',
            'supportive': 'Be empathetic, encouraging, and positive while being genuine'
        }
        
        top_comments_text = '\n'.join([
            f"- {c['body'][:200]}... (Score: {c['score']})"
            for c in top_comments[:5]
        ]) if top_comments else "No comments available"
        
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
- 50-200 words per suggestion
- Natural, human-like tone - write like a real Reddit user, not an AI
- Avoid: emdashes (--), excessive punctuation (!!!, ???), overly formal language, numbered lists, phrases like "As an AI" or "I hope this helps"
- Use simple sentence structure
- Sound conversational and casual like you'd see on Reddit
- No toxicity or spam
- This is a SUGGESTION - the user will review and manually post
- Each variation should be completely different from the others

Generate 3 different variations, separated by "---". Just write the suggestions, no labels like "Variation 1:" or numbers.
"""
        return prompt
    
    def _parse_response(self, response_text: str) -> List[str]:
        """Parse AI response into individual suggestions"""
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
    
    def refine_suggestion(
        self,
        submission: Dict[str, Any],
        context: Dict[str, Any],
        original_suggestion: str,
        strategy: str,
        refine_request: str
    ) -> Dict[str, Any]:
        """Refine a specific suggestion based on user feedback"""
        
        strategy_guidelines = {
            'informative': 'Provide valuable information, cite facts, be helpful and educational',
            'funny': 'Use witty Reddit-style humor, be clever but not cringe, match the thread tone',
            'contrarian': 'Offer a respectful alternative perspective, be thoughtful and well-reasoned',
            'supportive': 'Be empathetic, encouraging, and positive while being genuine'
        }
        
        prompt = f"""Refine a Reddit comment suggestion based on user feedback.

Thread Title: {submission['title']}
Subreddit: r/{submission['subreddit']}
Thread Content: {submission.get('selftext', 'N/A')[:500]}

Context Analysis:
- Dominant Tone: {context['dominant_tone']}
- Engagement Pattern: {context['engagement_pattern']}
- Controversy Level: {context['controversy_level']}
- Main Topics: {', '.join(context['main_topics'])}

Original Strategy: {strategy}
Strategy Guidelines: {strategy_guidelines.get(strategy, 'Be helpful and relevant')}

ORIGINAL SUGGESTION:
{original_suggestion}

USER'S REFINEMENT REQUEST:
{refine_request}

TASK:
Rewrite the original suggestion to address the user's refinement request while maintaining the same strategy and matching the thread's tone and style.

Requirements:
- 50-200 words
- Natural, human-like tone - write like a real Reddit user, not an AI
- Avoid: emdashes (--), excessive punctuation (!!!, ???), overly formal language, numbered lists, phrases like "As an AI" or "I hope this helps"
- Use simple sentence structure
- Sound conversational and casual like you'd see on Reddit
- No toxicity or spam
- This is a SUGGESTION - the user will review and manually post

Return ONLY the refined suggestion text, no explanations, no numbering, no labels.
"""
        
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_completion_tokens=4096,
                top_p=1,
                stream=False,
                stop=None
            )
            
            refined_text = (completion.choices[0].message.content or "").strip()
            
            return {
                "strategy": strategy,
                "text": refined_text,
                "confidence": 0.85
            }
        except Exception as e:
            return {
                "strategy": strategy,
                "text": f"Error refining suggestion: {str(e)}",
                "confidence": 0.0
            }


# Global instance
response_engine = ResponseEngine()
