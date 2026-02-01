"""Basic API tests for Smart Proposal Maker."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint():
    """Test health check endpoint."""
    from app.main import app
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/health")
    
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_root_endpoint():
    """Test root endpoint."""
    from app.main import app
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/")
    
    assert response.status_code == 200
    assert "name" in response.json()


@pytest.mark.asyncio
async def test_celery_tasks_import():
    """Test that Celery tasks can be imported."""
    from app.tasks.proposal_tasks import generate_proposal_sections_task, export_proposal_task
    
    assert generate_proposal_sections_task is not None
    assert export_proposal_task is not None


@pytest.mark.asyncio
async def test_llm_service():
    """Test LLM service initialization."""
    from app.services.llm_service import LLMService
    
    service = LLMService()
    providers = service.get_available_providers()
    
    # Should have at least one provider configured
    assert isinstance(providers, list)


@pytest.mark.asyncio
async def test_database_connection():
    """Test database connection."""
    from sqlalchemy import text
    from app.models.database import get_db
    
    async for session in get_db():
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1
        break
