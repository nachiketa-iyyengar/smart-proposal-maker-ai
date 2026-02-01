"""Celery tasks for proposal generation."""

import asyncio
import logging
from typing import List
from uuid import UUID

from app.models.database import AsyncSessionLocal
from app.models.models import Proposal, ProposalStatus
from app.services.proposal_generator import get_proposal_generator
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=2)
def generate_proposal_sections_task(
    self,
    proposal_id: str,
    sections: List[str],
) -> dict:
    """Generate proposal sections asynchronously.
    
    Args:
        proposal_id: UUID of the proposal
        sections: List of section IDs to generate
    """
    async def _generate():
        async with AsyncSessionLocal() as session:
            try:
                from sqlalchemy import select
                from sqlalchemy.orm import joinedload
                
                result = await session.execute(
                    select(Proposal)
                    .options(
                        joinedload(Proposal.rfp),
                        joinedload(Proposal.template),
                        joinedload(Proposal.author),
                    )
                    .where(Proposal.id == proposal_id)
                )
                proposal = result.scalar_one_or_none()
                
                if not proposal:
                    raise ValueError(f"Proposal {proposal_id} not found")
                
                # Generate sections
                generator = get_proposal_generator()
                result = await generator.generate_proposal(proposal, sections)
                
                await session.commit()
                
                return {
                    "status": "success",
                    "proposal_id": proposal_id,
                    "sections_generated": result["sections_generated"],
                    "total_cost": result["total_cost"],
                }
                
            except Exception as e:
                await session.rollback()
                logger.error(f"Proposal generation failed: {e}")
                raise self.retry(countdown=120, exc=e)
    
    return asyncio.run(_generate())


@celery_app.task(bind=True)
def export_proposal_task(
    self,
    proposal_id: str,
    format: str,
) -> dict:
    """Export proposal to specified format.
    
    Args:
        proposal_id: UUID of the proposal
        format: Export format (docx, pdf, pptx)
    """
    async def _export():
        async with AsyncSessionLocal() as session:
            try:
                from sqlalchemy import select
                from sqlalchemy.orm import joinedload
                
                result = await session.execute(
                    select(Proposal)
                    .options(
                        joinedload(Proposal.rfp),
                        joinedload(Proposal.template),
                        joinedload(Proposal.author),
                    )
                    .where(Proposal.id == proposal_id)
                )
                proposal = result.scalar_one_or_none()
                
                if not proposal:
                    raise ValueError(f"Proposal {proposal_id} not found")
                
                # Export
                generator = get_proposal_generator()
                file_bytes, filename = await generator.export_to_format(
                    proposal, format
                )
                
                # Upload to storage
                from app.services.storage import get_storage_service
                storage = get_storage_service()
                
                ext = filename.rsplit(".", 1)[-1]
                upload_result = await storage.upload_file(
                    bucket_type="exports",
                    file_data=file_bytes.read(),
                    original_filename=filename,
                    content_type=f"application/{ext}",
                )
                
                # Update proposal
                proposal.export_path = upload_result["storage_path"]
                await session.commit()
                
                return {
                    "status": "success",
                    "proposal_id": proposal_id,
                    "filename": filename,
                    "storage_path": upload_result["storage_path"],
                }
                
            except Exception as e:
                await session.rollback()
                logger.error(f"Proposal export failed: {e}")
                raise
    
    return asyncio.run(_export())
