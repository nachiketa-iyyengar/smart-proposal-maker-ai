"""Template API endpoints."""

import io
from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user, require_author
from app.models.database import get_db
from app.models.models import Template, User
from app.models.schemas import (
    TemplateCreate,
    TemplateListResponse,
    TemplateResponse,
    TemplateUpdate,
)
from app.services.storage import get_storage_service
from app.services.template_engine import get_template_engine

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.get("", response_model=List[TemplateListResponse])
async def list_templates(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """List all active templates."""
    result = await db.execute(
        select(Template).where(Template.is_active == True)
    )
    return result.scalars().all()


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Get template details."""
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return template


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    template_data: TemplateCreate,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Create a new template (metadata only)."""
    # Validate structure
    engine = get_template_engine()
    is_valid, errors = engine.validate_template_structure(template_data.structure.model_dump())
    
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail={"message": "Invalid template structure", "errors": errors}
        )
    
    template = Template(
        name=template_data.name,
        description=template_data.description,
        version=template_data.version,
        is_default=template_data.is_default,
        structure=template_data.structure.model_dump(),
        condition_rules=template_data.condition_rules.model_dump() if template_data.condition_rules else None,
        storage_path="",  # Will be updated when file is uploaded
        original_filename="",
        file_size=0,
        created_by=current_user.id,
    )
    
    db.add(template)
    await db.commit()
    await db.refresh(template)
    
    return template


@router.post("/{template_id}/upload", response_model=TemplateResponse)
async def upload_template_file(
    template_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Upload template DOCX file."""
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Validate file type
    if not file.filename.endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only DOCX files allowed")
    
    # Read file
    content = await file.read()
    
    # Upload to storage
    storage = get_storage_service()
    upload_result = await storage.upload_file(
        bucket_type="templates",
        file_data=content,
        original_filename=file.filename,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    
    # Update template
    template.storage_path = upload_result["storage_path"]
    template.original_filename = file.filename
    template.file_size = upload_result["size"]
    
    await db.commit()
    await db.refresh(template)
    
    return template


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: UUID,
    template_data: TemplateUpdate,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Update template."""
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    if template_data.name:
        template.name = template_data.name
    if template_data.description is not None:
        template.description = template_data.description
    if template_data.is_default is not None:
        template.is_default = template_data.is_default
    if template_data.structure:
        engine = get_template_engine()
        is_valid, errors = engine.validate_template_structure(template_data.structure.model_dump())
        if not is_valid:
            raise HTTPException(
                status_code=400,
                detail={"message": "Invalid template structure", "errors": errors}
            )
        template.structure = template_data.structure.model_dump()
    
    await db.commit()
    await db.refresh(template)
    
    return template


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: UUID,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Soft delete template."""
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    template.is_active = False
    await db.commit()


@router.post("/{template_id}/validate")
async def validate_template_structure(
    template_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Validate template structure and return condition evaluation report."""
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    engine = get_template_engine()
    is_valid, errors = engine.validate_template_structure(template.structure or {})
    
    return {
        "valid": is_valid,
        "errors": errors,
        "structure": template.structure,
    }
