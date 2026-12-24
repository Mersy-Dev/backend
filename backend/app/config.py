from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"
    jwt_secret: str = "dev-only-secret-change-me-dev-only-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000"
    max_submission_chars: int = 20000
    contact_email: str = ""
    source_cache_enabled: bool = True
    semantic_scholar_api_key: str = ""
    semantic_scholar_snippets_enabled: bool = False
    openalex_api_key: str = ""
    openalex_semantic_enabled: bool = True
    embedding_model_path: str = ""
    embedding_batch_size: int = 32
    retrieval_max_passages_to_embed: int = 40
    embedding_warmup_on_startup: bool = True
    max_claims_retrieval: int = 10
    retrieval_session_budget_seconds: float = 120.0
    retrieval_rank_fusion: bool = False
    reference_title_match_threshold: float = 0.85
    reference_author_match_threshold: float = 0.50
    reference_partial_threshold: float = 0.50
    reference_venue_match_threshold: float = 0.80


settings = Settings()
