"""Celery tasks for proposal generation."""

import asyncio
import json
import logging
from typing import List

import redis
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.config import get_settings
from app.models.database import AsyncSessionLocal
from app.models.models import Proposal
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)
settings = get_settings()

redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)


def _publish_progress(proposal_id: str, data: dict):
    """Publish progress to Redis."""
    try:
        redis_client.publish(f"proposal:{proposal_id}:progress", json.dumps(data))
        redis_client.setex(f"proposal:{proposal_id}:state", 3600, json.dumps(data))
    except Exception as e:
        logger.error(f"Failed to publish progress: {e}")


async def _generate_with_llm(prompt: str) -> dict:
    """Generate content using LLM - creates fresh service each time to avoid loop issues."""
    # Import here to ensure fresh instance
    from app.services.llm_service import LLMService
    
    llm = LLMService()
    response = await llm.complete(
        prompt=prompt,
        temperature=0.7,
        max_tokens=2000,
    )
    return response


async def _generate_single_section(section_id: str, rfp_data: dict):
    """Generate a single section using LLM."""
    prompt_templates = {
        "executive_summary": f"""Write an Executive Summary for a proposal.

Customer: {rfp_data.get('customer_name', 'the Customer')}
RFP Title: {rfp_data.get('title', 'RFP')}

Write a compelling executive summary (300-500 words) that demonstrates understanding of customer needs.
""",
        "solution_overview": f"""Describe the solution overview for this proposal.

Customer: {rfp_data.get('customer_name', 'the Customer')}
Requirements: {rfp_data.get('requirements', 'N/A')[:1000]}

Write a comprehensive solution overview (400-600 words).
""",
        "technical_approach": f"""Detail the technical approach for implementing this solution.

Requirements: {rfp_data.get('requirements', 'N/A')[:1000]}

Write about technology stack, architecture, and implementation methodology.
""",
    }
    
    prompt = prompt_templates.get(section_id, f"Generate {section_id} content for the proposal.")
    
    response = await _generate_with_llm(prompt)
    
    return {
        "content": response["content"],
        "cost": response.get("total_cost", 0),
    }


@celery_app.task(bind=True, max_retries=2)
def generate_proposal_sections_task(self, proposal_id: str, sections: List[str]) -> dict:
    """Generate proposal sections with progress updates."""
    task_id = self.request.id
    
    async def _run():
        session = AsyncSessionLocal()
        
        try:
            # Fetch proposal data
            result = await session.execute(
                select(Proposal)
                .options(
                    joinedload(Proposal.rfp),
                    joinedload(Proposal.template),
                )
                .where(Proposal.id == proposal_id)
            )
            proposal = result.scalar_one_or_none()
            
            if not proposal:
                raise ValueError(f"Proposal {proposal_id} not found")
            
            # Extract RFP data for prompts
            rfp_data = {
                "title": proposal.rfp.title if proposal.rfp else "",
                "customer_name": proposal.rfp.customer_name if proposal.rfp else "",
                "requirements": str(proposal.rfp.requirements) if proposal.rfp and proposal.rfp.requirements else "",
            }
            
            _publish_progress(proposal_id, {
                "status": "starting",
                "task_id": task_id,
                "message": "Initializing AI generation...",
                "progress": 0.0,
                "current_section": None,
                "sections_total": len(sections),
                "sections_completed": 0,
            })
            
            total_cost = 0.0
            generated_sections = {}
            
            for i, section in enumerate(sections):
                _publish_progress(proposal_id, {
                    "status": "generating",
                    "task_id": task_id,
                    "message": f"Generating {section.replace('_', ' ').title()}...",
                    "progress": i / len(sections),
                    "current_section": section,
                    "sections_total": len(sections),
                    "sections_completed": i,
                })
                
                # Generate section content - create fresh LLM service each time
                result = await _generate_single_section(section, rfp_data)
                generated_sections[section] = result["content"]
                total_cost += result["cost"]
                
                _publish_progress(proposal_id, {
                    "status": "generating",
                    "task_id": task_id,
                    "message": f"Completed {section.replace('_', ' ').title()}",
                    "progress": (i + 1) / len(sections),
                    "current_section": section,
                    "sections_total": len(sections),
                    "sections_completed": i + 1,
                })
            
            # Update proposal in database
            proposal.generated_sections = generated_sections
            proposal.generation_cost = (proposal.generation_cost or 0) + total_cost
            await session.commit()
            
            _publish_progress(proposal_id, {
                "status": "completed",
                "task_id": task_id,
                "message": "All sections generated successfully!",
                "progress": 1.0,
                "current_section": None,
                "sections_total": len(sections),
                "sections_completed": len(sections),
                "total_cost": total_cost,
            })
            
            return {
                "status": "success",
                "proposal_id": proposal_id,
                "sections_generated": len(sections),
                "total_cost": total_cost,
            }
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Generation failed: {e}")
            
            _publish_progress(proposal_id, {
                "status": "failed",
                "task_id": task_id,
                "message": f"Generation failed: {str(e)}",
                "progress": 0.0,
                "error": str(e),
            })
            
            raise self.retry(countdown=60, exc=e)
            
        finally:
            await session.close()
    
    # Run in a fresh event loop to avoid loop conflicts
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(bind=True)
def export_proposal_task(self, proposal_id: str, format: str) -> dict:
    """Export proposal to specified format."""
    async def _run():
        session = AsyncSessionLocal()
        try:
            from app.services.proposal_generator import ProposalGenerator
            from app.services.storage import get_storage_service
            
            result = await session.execute(
                select(Proposal).where(Proposal.id == proposal_id)
            )
            proposal = result.scalar_one_or_none()
            
            if not proposal:
                raise ValueError(f"Proposal {proposal_id} not found")
            
            generator = ProposalGenerator()
            file_bytes, filename = await generator.export_to_format(proposal, format)
            
            storage = get_storage_service()
            ext = filename.rsplit(".", 1)[-1]
            upload_result = await storage.upload_file(
                bucket_type="exports",
                file_data=file_bytes.read(),
                original_filename=filename,
                content_type=f"application/{ext}",
            )
            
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
            logger.error(f"Export failed: {e}")
            raise
        finally:
            await session.close()
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()
