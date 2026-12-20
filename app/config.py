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
    embedding_model_path: str = ""
    embedding_batch_size: int = 32


settings = Settings()
