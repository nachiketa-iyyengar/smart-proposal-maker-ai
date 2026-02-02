"""System API endpoints for configuration and status."""

from typing import Any, List

from fastapi import APIRouter, Depends

from seed import seed_database
from app.core.config import get_settings
from app.core.security import get_current_user, require_admin
from app.models.models import User
from app.services.llm_service import get_llm_service, PROVIDER_PRICING

router = APIRouter(prefix="/system", tags=["System"])


@router.get("/providers")
async def list_providers(
    current_user: User = Depends(get_current_user),
) -> Any:
    """List available LLM providers and their configuration."""
    llm_service = get_llm_service()
    settings = get_settings()
    
    available = llm_service.get_available_providers()
    
    # Use resolved default (auto-detected if not explicitly set)
    resolved_default = settings.resolved_default_provider
    
    providers = []
    for provider in ["ollama", "google", "openai", "moonshot", "anthropic"]:

        providers.append({
            "name": provider,
            "available": provider in available,
            "is_default": provider == resolved_default,
            "models": llm_service.get_provider_models(provider),
            "pricing": PROVIDER_PRICING.get(provider, {}),
        })
    
    return {
        "default_provider": resolved_default,
        "configured_default": settings.default_llm_provider,  # null if auto-detect
        "providers": providers,
    }


@router.get("/config")
async def get_config(
    current_user: User = Depends(get_current_user),
) -> Any:
    """Get system configuration (safe values only)."""
    settings = get_settings()
    
    return {
        "app_name": settings.app_name,
        "app_version": settings.app_version,
        "default_llm_provider": settings.resolved_default_provider,
        "configured_provider": settings.default_llm_provider,
        "cost_alert_threshold": settings.cost_alert_threshold,
        "cost_daily_budget": settings.cost_daily_budget,
        "enable_cost_alerts": settings.enable_cost_alerts,
        "max_upload_size_mb": settings.max_upload_size_mb,
        "ocr_enabled": settings.ocr_enabled,
    }


@router.get("/health")
async def health_check() -> Any:
    """Health check endpoint."""
    llm_service = get_llm_service()
    available_providers = llm_service.get_available_providers()
    
    return {
        "status": "healthy",
        "llm_providers": available_providers,
        "llm_ready": len(available_providers) > 0,
    }


@router.post("/seed")
async def run_seed(
    admin: User = Depends(require_admin),
) -> Any:
    """Seed database with initial data (admin only)."""
    await seed_database()
    return {"status": "success", "message": "Database seeded"}
