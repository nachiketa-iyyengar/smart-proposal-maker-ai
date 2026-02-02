"""Proposal API endpoints."""

from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.security import (
    get_current_user,
    require_author,
    require_supervisor,
)
from app.models.database import get_db
from app.models.models import Comment, Proposal, ProposalStatus, User
from app.models.schemas import (
    SectionCommentCreate,
    SectionCommentResponse,
    ProposalCreate,
    ProposalDetailResponse,
    ProposalGenerateRequest,
    ProposalListResponse,
    ProposalResponse,
    ProposalStatusUpdate,
    ProposalUpdate,
    ExportRequest,
    ExportResponse,
)
from app.services.proposal_generator import get_proposal_generator
from app.services.storage import get_storage_service
from app.tasks.proposal_tasks import generate_proposal_sections_task, export_proposal_task

router = APIRouter(prefix="/proposals", tags=["Proposals"])


@router.get("", response_model=List[ProposalListResponse])
async def list_proposals(
    status: ProposalStatus = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """List proposals. Authors see their own, supervisors see all."""
    query = select(Proposal).options(
        joinedload(Proposal.author),
        joinedload(Proposal.rfp),
        joinedload(Proposal.template),
    )
    
    # Filter by role
    if current_user.role.value == "author":
        query = query.where(Proposal.author_id == current_user.id)
    
    if status:
        query = query.where(Proposal.status == status)
    
    query = query.order_by(Proposal.created_at.desc())
    
    result = await db.execute(query)
    return result.scalars().unique().all()


@router.get("/{proposal_id}", response_model=ProposalDetailResponse)
async def get_proposal(
    proposal_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Get proposal details."""
    result = await db.execute(
        select(Proposal)
        .options(
            joinedload(Proposal.author),
            joinedload(Proposal.supervisor),
            joinedload(Proposal.rfp),
            joinedload(Proposal.template),
            joinedload(Proposal.collaborators),
            joinedload(Proposal.comments),
            joinedload(Proposal.references),
        )
        .where(Proposal.id == proposal_id)
    )
    proposal = result.unique().scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    # Check permissions
    has_access = (
        proposal.author_id == current_user.id
        or proposal.supervisor_id == current_user.id
        or current_user.id in [c.id for c in proposal.collaborators]
        or current_user.role.value in ["supervisor", "admin"]
    )
    
    if not has_access:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return proposal


@router.post("", response_model=ProposalResponse, status_code=status.HTTP_201_CREATED)
async def create_proposal(
    proposal_data: ProposalCreate,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Create a new proposal."""
    from app.models.models import RFP, Template, Reference
    
    # Validate template exists
    template_result = await db.execute(
        select(Template).where(Template.id == proposal_data.template_id)
    )
    template = template_result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Validate RFP exists
    rfp_result = await db.execute(
        select(RFP).where(RFP.id == proposal_data.rfp_id)
    )
    rfp = rfp_result.scalar_one_or_none()
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    # Validate supervisor exists and has appropriate role
    supervisor_result = await db.execute(
        select(User).where(User.id == proposal_data.supervisor_id)
    )
    supervisor = supervisor_result.scalar_one_or_none()
    if not supervisor:
        raise HTTPException(status_code=404, detail="Supervisor not found")
    if supervisor.role.value not in ["supervisor", "admin"]:
        raise HTTPException(status_code=400, detail="Selected supervisor must have supervisor or admin role")
    
    # Create proposal
    proposal = Proposal(
        title=proposal_data.title,
        template_id=proposal_data.template_id,
        rfp_id=proposal_data.rfp_id,
        author_id=current_user.id,
        supervisor_id=proposal_data.supervisor_id,
        status=ProposalStatus.DRAFT,
        content={},  # Will be populated from template
        generated_sections={},
    )
    
    # Add references if specified
    if proposal_data.reference_ids:
        for ref_id in proposal_data.reference_ids:
            ref_result = await db.execute(select(Reference).where(Reference.id == ref_id))
            ref = ref_result.scalar_one_or_none()
            if ref:
                proposal.references.append(ref)
    
    db.add(proposal)
    await db.commit()
    await db.refresh(proposal)
    
    # Reload with relationships
    result = await db.execute(
        select(Proposal)
        .options(
            joinedload(Proposal.author),
            joinedload(Proposal.supervisor),
            joinedload(Proposal.rfp),
            joinedload(Proposal.template),
        )
        .where(Proposal.id == proposal.id)
    )
    proposal = result.unique().scalar_one()
    
    return proposal


@router.post("/{proposal_id}/generate")
async def generate_proposal_content(
    proposal_id: UUID,
    request: ProposalGenerateRequest,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Queue AI generation for proposal sections."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    # Check ownership
    if proposal.author_id != current_user.id and current_user.role.value not in ["supervisor", "admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Queue generation task
    task = generate_proposal_sections_task.delay(
        str(proposal_id),
        request.sections or ["executive_summary", "solution_overview", "technical_approach"]
    )
    
    return {
        "status": "queued",
        "task_id": task.id,
        "proposal_id": proposal_id,
    }


@router.put("/{proposal_id}", response_model=ProposalResponse)
async def update_proposal(
    proposal_id: UUID,
    proposal_data: ProposalUpdate,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Update proposal content."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    # Check edit permissions
    if proposal.locked_by and proposal.locked_by != current_user.id:
        raise HTTPException(
            status_code=423,
            detail=f"Proposal is locked by another user"
        )
    
    if proposal.status in [ProposalStatus.LOCKED, ProposalStatus.APPROVED]:
        raise HTTPException(
            status_code=400,
            detail="Cannot edit locked or approved proposal"
        )
    
    # Update content
    if proposal_data.title:
        proposal.title = proposal_data.title
    if proposal_data.content:
        proposal.content = {**proposal.content, **proposal_data.content}
    if proposal_data.supervisor_id:
        proposal.supervisor_id = proposal_data.supervisor_id
    
    await db.commit()
    await db.refresh(proposal)
    
    return proposal


@router.post("/{proposal_id}/lock")
async def lock_proposal(
    proposal_id: UUID,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Lock proposal for editing (single-editor model)."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    if proposal.locked_by and proposal.locked_by != current_user.id:
        raise HTTPException(status_code=423, detail="Proposal is already locked")
    
    from datetime import datetime
    proposal.locked_by = current_user.id
    proposal.locked_at = datetime.utcnow()
    
    await db.commit()
    
    return {"status": "locked", "locked_by": current_user.id}


@router.post("/{proposal_id}/unlock")
async def unlock_proposal(
    proposal_id: UUID,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Unlock proposal."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    if proposal.locked_by != current_user.id and current_user.role.value not in ["supervisor", "admin"]:
        raise HTTPException(status_code=403, detail="Not authorized to unlock")
    
    proposal.locked_by = None
    proposal.locked_at = None
    
    await db.commit()
    
    return {"status": "unlocked"}


@router.post("/{proposal_id}/submit")
async def submit_proposal(
    proposal_id: UUID,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Submit proposal for review."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    if proposal.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only author can submit")
    
    if not proposal.supervisor_id:
        raise HTTPException(status_code=400, detail="No supervisor assigned")
    
    from datetime import datetime
    proposal.status = ProposalStatus.PENDING_APPROVAL
    proposal.submitted_at = datetime.utcnow()
    proposal.locked_by = None  # Release lock
    
    await db.commit()
    
    return {"status": "submitted", "proposal_id": proposal_id}


@router.post("/{proposal_id}/review")
async def review_proposal(
    proposal_id: UUID,
    review_data: ProposalStatusUpdate,
    current_user: User = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Review and approve/reject proposal (supervisor only)."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    from datetime import datetime
    
    if review_data.status == ProposalStatus.APPROVED:
        proposal.status = ProposalStatus.APPROVED
        proposal.approved_at = datetime.utcnow()
    elif review_data.status == ProposalStatus.REVISION_NEEDED:
        proposal.status = ProposalStatus.REVISION_NEEDED
    elif review_data.status == ProposalStatus.LOCKED:
        proposal.status = ProposalStatus.LOCKED
        proposal.locked_at_final = datetime.utcnow()
    
    await db.commit()
    
    return {"status": proposal.status.value, "proposal_id": proposal_id}


@router.post("/{proposal_id}/comments", response_model=SectionCommentResponse)
async def add_comment(
    proposal_id: UUID,
    comment_data: SectionCommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Add a comment to a proposal section."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    # Check user has access
    has_access = (
        proposal.author_id == current_user.id
        or proposal.supervisor_id == current_user.id
        or current_user.id in [c.id for c in proposal.collaborators]
        or current_user.role.value in ["supervisor", "admin"]
    )
    
    if not has_access:
        raise HTTPException(status_code=403, detail="Access denied")
    
    comment = Comment(
        proposal_id=proposal_id,
        user_id=current_user.id,
        section_id=comment_data.section_id,
        content=comment_data.content,
        parent_id=comment_data.parent_id,
    )
    
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    
    # Return with user_name for frontend display
    return {
        "id": comment.id,
        "section_id": comment.section_id,
        "content": comment.content,
        "user_id": comment.user_id,
        "user_name": current_user.full_name,
        "parent_id": comment.parent_id,
        "is_resolved": comment.is_resolved,
        "created_at": comment.created_at,
    }


@router.post("/{proposal_id}/export")
async def export_proposal(
    proposal_id: UUID,
    export_request: ExportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Queue proposal export."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    # Queue export task
    task = export_proposal_task.delay(
        str(proposal_id),
        export_request.format
    )
    
    return {
        "status": "queued",
        "task_id": task.id,
        "format": export_request.format,
    }


@router.get("/{proposal_id}/download")
async def download_proposal(
    proposal_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Get download URL for exported proposal."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    if not proposal.export_path:
        raise HTTPException(status_code=400, detail="Proposal not exported yet")
    
    storage = get_storage_service()
    object_name = proposal.export_path.split("/")[1]
    url = await storage.get_presigned_url("exports", object_name, expires=3600)
    
    return {"download_url": url}
