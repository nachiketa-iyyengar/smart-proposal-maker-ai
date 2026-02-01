"""Cost tracking and alerting service."""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.database import AsyncSessionLocal
from app.models.models import CostTracking
from app.services.llm_service import PROVIDER_PRICING

logger = logging.getLogger(__name__)
settings = get_settings()


class CostTracker:
    """Track AI usage costs and send alerts."""
    
    def __init__(self):
        self.alert_threshold = settings.cost_alert_threshold
        self.daily_budget = settings.cost_daily_budget
    
    async def log_cost(
        self,
        entity_type: str,
        entity_id: UUID,
        provider: str,
        model: str,
        operation: str,
        input_tokens: int,
        output_tokens: int,
        cost: float,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Log a cost entry.
        
        Args:
            entity_type: Type of entity (rfp, proposal, reference)
            entity_id: UUID of the entity
            provider: AI provider (openai, anthropic)
            model: Model name
            operation: Type of operation (shredding, generation, embedding)
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            cost: Total cost in USD
            metadata: Additional metadata
        """
        async with AsyncSessionLocal() as session:
            try:
                # Calculate individual costs (approximate)
                cost_entry = CostTracking(
                    entity_type=entity_type,
                    entity_id=entity_id,
                    provider=provider,
                    model=model,
                    operation=operation,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=input_tokens + output_tokens,
                    input_cost=cost * 0.3,  # Approximate split
                    output_cost=cost * 0.7,
                    total_cost=cost,
                    details=metadata or {},
                )
                
                session.add(cost_entry)
                await session.commit()
                
                logger.info(
                    f"Cost logged: {operation} for {entity_type}={entity_id} "
                    f"cost=${cost:.4f}"
                )
                
                # Check for alerts
                await self._check_alerts(session, entity_type, entity_id)
                
            except Exception as e:
                await session.rollback()
                logger.error(f"Failed to log cost: {e}")
    
    async def _check_alerts(
        self,
        session: AsyncSession,
        entity_type: str,
        entity_id: UUID,
    ) -> None:
        """Check if cost alerts should be triggered."""
        if not settings.enable_cost_alerts:
            return
        
        # Get entity cost
        entity_cost = await self.get_entity_cost(session, entity_type, entity_id)
        
        if entity_cost >= self.alert_threshold:
            logger.warning(
                f"COST ALERT: {entity_type}={entity_id} has accumulated "
                f"${entity_cost:.2f} (threshold: ${self.alert_threshold:.2f})"
            )
            # TODO: Send actual notification (email, Slack, etc.)
        
        # Check daily budget
        daily_cost = await self.get_daily_cost(session)
        if daily_cost >= self.daily_budget * 0.8:  # 80% warning
            logger.warning(
                f"DAILY BUDGET ALERT: ${daily_cost:.2f} spent today "
                f"(budget: ${self.daily_budget:.2f})"
            )
    
    async def get_entity_cost(
        self,
        session: AsyncSession,
        entity_type: str,
        entity_id: UUID,
    ) -> float:
        """Get total cost for an entity."""
        result = await session.execute(
            select(func.sum(CostTracking.total_cost)).where(
                CostTracking.entity_type == entity_type,
                CostTracking.entity_id == entity_id,
            )
        )
        return result.scalar() or 0.0
    
    async def get_daily_cost(self, session: AsyncSession) -> float:
        """Get total cost for today."""
        today = datetime.utcnow().date()
        tomorrow = today + timedelta(days=1)
        
        result = await session.execute(
            select(func.sum(CostTracking.total_cost)).where(
                CostTracking.created_at >= today,
                CostTracking.created_at < tomorrow,
            )
        )
        return result.scalar() or 0.0
    
    async def get_monthly_cost(self, session: AsyncSession) -> float:
        """Get total cost for current month."""
        now = datetime.utcnow()
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        result = await session.execute(
            select(func.sum(CostTracking.total_cost)).where(
                CostTracking.created_at >= start_of_month,
            )
        )
        return result.scalar() or 0.0
    
    async def get_cost_breakdown(
        self,
        session: AsyncSession,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get cost breakdown for the last N days."""
        since = datetime.utcnow() - timedelta(days=days)
        
        # By operation
        operation_result = await session.execute(
            select(
                CostTracking.operation,
                func.sum(CostTracking.total_cost).label("total"),
                func.sum(CostTracking.total_tokens).label("tokens"),
            )
            .where(CostTracking.created_at >= since)
            .group_by(CostTracking.operation)
        )
        by_operation = [
            {
                "operation": row.operation,
                "cost": round(row.total, 4),
                "tokens": row.tokens,
            }
            for row in operation_result.all()
        ]
        
        # By model
        model_result = await session.execute(
            select(
                CostTracking.model,
                func.sum(CostTracking.total_cost).label("total"),
            )
            .where(CostTracking.created_at >= since)
            .group_by(CostTracking.model)
        )
        by_model = {
            row.model: round(row.total, 4)
            for row in model_result.all()
        }
        
        # Total
        total_result = await session.execute(
            select(func.sum(CostTracking.total_cost)).where(
                CostTracking.created_at >= since
            )
        )
        total = total_result.scalar() or 0.0
        
        return {
            "period_days": days,
            "total_cost": round(total, 4),
            "by_operation": by_operation,
            "by_model": by_model,
            "alert_threshold": self.alert_threshold,
            "daily_budget": self.daily_budget,
        }
    
    def get_pricing_info(self) -> Dict[str, Any]:
        """Get current pricing for all providers."""
        return PROVIDER_PRICING
    
    def format_cost_alert(self, entity_type: str, entity_id: UUID, cost: float) -> str:
        """Format a cost alert message."""
        return f"""
⚠️ COST ALERT

Entity: {entity_type} ({entity_id})
Accumulated Cost: ${cost:.2f}
Alert Threshold: ${self.alert_threshold:.2f}

Please review usage and consider:
- Using a smaller model (GPT-4o-mini instead of GPT-4o)
- Reducing context length
- Optimizing prompts

Time: {datetime.utcnow().isoformat()}
"""


# Singleton instance
_cost_tracker: Optional[CostTracker] = None


def get_cost_tracker() -> CostTracker:
    """Get cost tracker singleton."""
    global _cost_tracker
    if _cost_tracker is None:
        _cost_tracker = CostTracker()
    return _cost_tracker
