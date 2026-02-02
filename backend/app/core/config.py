"""Application configuration."""

from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )
    
    # Application
    app_name: str = "Smart Proposal Maker"
    app_version: str = "0.1.0"
    debug: bool = False
    
    # Database
    database_url: str = "postgresql+asyncpg://spm_user:spm_password@localhost:5432/smart_proposal_maker"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    
    # JWT
    jwt_secret: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24
    
    # MinIO (S3-compatible storage)
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket_templates: str = "templates"
    minio_bucket_rfps: str = "rfps"
    minio_bucket_proposals: str = "proposals"
    minio_bucket_references: str = "references"
    minio_bucket_exports: str = "exports"
    
    # ChromaDB (Vector Database)
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    
    # AI Providers
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    moonshot_api_key: Optional[str] = None  # Moonshot AI / Kimi
    google_api_key: Optional[str] = None  # Google Gemini
    ollama_base_url: Optional[str] = None  # Ollama local LLM (e.g., http://localhost:11434)
    ollama_model: Optional[str] = None  # Default: llama3:70b
    # Auto-detect default provider based on available API keys
    default_llm_provider: Optional[str] = None  # ollama | google | openai | moonshot | anthropic | None=auto-detect
    default_llm_model: Optional[str] = None  # None=use provider default
    
    @property
    def resolved_default_provider(self) -> str:
        """Determine default LLM provider based on available API keys."""
        # If explicitly set, use it
        if self.default_llm_provider:
            return self.default_llm_provider
        # Auto-detect based on available keys (priority: ollama > google > moonshot > openai > anthropic)
        if self.ollama_base_url:
            return "ollama"
        if self.google_api_key:
            return "google"
        if self.moonshot_api_key:
            return "moonshot"
        if self.openai_api_key:
            return "openai"
        if self.anthropic_api_key:
            return "anthropic"
        # Fallback - will fail gracefully later with helpful error
        return "openai"

    
    # Azure AD (for SharePoint)
    azure_client_id: Optional[str] = None
    azure_client_secret: Optional[str] = None
    azure_tenant_id: Optional[str] = None
    sharepoint_site_id: Optional[str] = None
    
    # Cost Tracking
    cost_alert_threshold: float = 10.0  # USD
    cost_daily_budget: float = 50.0  # USD
    enable_cost_alerts: bool = True
    
    # File Upload
    max_upload_size_mb: int = 100
    allowed_rfp_extensions: List[str] = [".pdf", ".docx", ".doc"]
    allowed_template_extensions: List[str] = [".docx"]
    allowed_reference_extensions: List[str] = [".pdf", ".docx", ".doc", ".txt", ".md"]
    
    # Processing
    ocr_enabled: bool = True
    max_chunk_size: int = 4000
    chunk_overlap: int = 200
    
    @property
    def minio_buckets(self) -> dict:
        """Get all MinIO bucket names."""
        return {
            "templates": self.minio_bucket_templates,
            "rfps": self.minio_bucket_rfps,
            "proposals": self.minio_bucket_proposals,
            "references": self.minio_bucket_references,
            "exports": self.minio_bucket_exports,
        }
    
    @property
    def database_url_async(self) -> str:
        """Get async database URL."""
        if "postgresql://" in self.database_url:
            return self.database_url.replace("postgresql://", "postgresql+asyncpg://")
        return self.database_url


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
