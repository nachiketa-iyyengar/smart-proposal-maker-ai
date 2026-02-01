"""Celery tasks for document processing."""

import asyncio
import logging
from uuid import UUID

from app.models.database import AsyncSessionLocal
from app.models.models import RFP, ProcessingStatus, Reference
from app.services.rfp_processor import get_rfp_processor
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3)
def process_rfp_task(self, rfp_id: str) -> dict:
    """Process an RFP document asynchronously.
    
    Args:
        rfp_id: UUID of the RFP to process
        
    Returns:
        Dict with processing result
    """
    async def _process():
        async with AsyncSessionLocal() as session:
            try:
                # Get RFP
                from sqlalchemy import select
                result = await session.execute(
                    select(RFP).where(RFP.id == rfp_id)
                )
                rfp = result.scalar_one_or_none()
                
                if not rfp:
                    raise ValueError(f"RFP {rfp_id} not found")
                
                # Process
                processor = get_rfp_processor()
                rfp = await processor.process_rfp(rfp)
                
                await session.commit()
                
                return {
                    "status": "success",
                    "rfp_id": rfp_id,
                    "processing_status": rfp.processing_status.value,
                    "requirements_count": len(rfp.requirements or []),
                    "risks_count": len(rfp.risks or []),
                }
                
            except Exception as e:
                await session.rollback()
                logger.error(f"RFP processing failed: {e}")
                
                # Retry with exponential backoff
                retry_count = self.request.retries
                if retry_count < 3:
                    raise self.retry(countdown=60 * (2 ** retry_count), exc=e)
                
                # Update status to failed
                result = await session.execute(
                    select(RFP).where(RFP.id == rfp_id)
                )
                rfp = result.scalar_one_or_none()
                if rfp:
                    rfp.processing_status = ProcessingStatus.FAILED
                    rfp.processing_error = str(e)
                    await session.commit()
                
                return {
                    "status": "failed",
                    "rfp_id": rfp_id,
                    "error": str(e),
                }
    
    return asyncio.run(_process())


@celery_app.task(bind=True, max_retries=2)
def process_reference_task(self, reference_id: str) -> dict:
    """Process a reference document for indexing.
    
    Args:
        reference_id: UUID of the reference to process
    """
    async def _process():
        async with AsyncSessionLocal() as session:
            try:
                from sqlalchemy import select
                result = await session.execute(
                    select(Reference).where(Reference.id == reference_id)
                )
                reference = result.scalar_one_or_none()
                
                if not reference:
                    raise ValueError(f"Reference {reference_id} not found")
                
                reference.processing_status = ProcessingStatus.PROCESSING
                await session.commit()
                
                # Extract text and index
                # TODO: Implement full indexing with ChromaDB
                
                reference.processing_status = ProcessingStatus.COMPLETED
                reference.is_indexed = True
                await session.commit()
                
                return {
                    "status": "success",
                    "reference_id": reference_id,
                }
                
            except Exception as e:
                await session.rollback()
                logger.error(f"Reference processing failed: {e}")
                
                result = await session.execute(
                    select(Reference).where(Reference.id == reference_id)
                )
                reference = result.scalar_one_or_none()
                if reference:
                    reference.processing_status = ProcessingStatus.FAILED
                    await session.commit()
                
                raise self.retry(countdown=60, exc=e)
    
    return asyncio.run(_process())
