from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Database
    database_url: str
    
    # Reddit OAuth2 (optional - for when you get Reddit API access)
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_redirect_uri: str = "http://localhost:8000/auth/reddit/callback"
    reddit_user_agent: str = "RedditIntelliAssistant/1.0"
    
    # Google Gemini AI
    gemini_api_key: str
    
    # ScrapeCreators API (fallback Reddit API)
    scrapecreators_api_key: str = "CI8j5ANWMSSZ99fhEO1v1Q1kmJx1"
    
    # Groq AI (primary AI provider)
    groq_api_key: str
    
    # Backend
    secret_key: str
    backend_url: str = "http://localhost:8000"
    
    # Frontend
    frontend_url: str = "http://localhost:3000"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False
    )


# Global settings instance
settings = Settings()
