"""RFP API endpoints."""

from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user, require_author
from app.models.database import get_db
from app.models.models import RFP, User
from app.models.schemas import (
    RFPCreate,
    RFPListResponse,
    RFPResponse,
    RFPUpdate,
)
from app.services.rfp_processor import get_rfp_processor
from app.services.storage import get_storage_service
from app.tasks.document_tasks import process_rfp_task

router = APIRouter(prefix="/rfps", tags=["RFPs"])


@router.get("", response_model=List[RFPListResponse])
async def list_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """List all RFPs and requirements documents."""
    result = await db.execute(select(RFP).order_by(RFP.created_at.desc()))
    return result.scalars().all()


@router.get("/{rfp_id}", response_model=RFPResponse)
async def get_rfp(
    rfp_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Get RFP details with extracted data."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    return rfp


@router.post("/upload", response_model=RFPResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = None,
    customer_name: str = None,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Upload and process an RFP or requirements document."""
    # Validate file type - supports RFPs, requirements docs, SOWs
    allowed_exts = (".pdf", ".docx", ".doc", ".txt")
    if not any(file.filename.lower().endswith(ext) for ext in allowed_exts):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(allowed_exts)}"
        )
    
    # Read file
    content = await file.read()
    
    # Upload to storage
    storage = get_storage_service()
    upload_result = await storage.upload_file(
        bucket_type="rfps",
        file_data=content,
        original_filename=file.filename,
    )
    
    # Create RFP record
    rfp = RFP(
        title=title or file.filename,
        customer_name=customer_name,
        storage_path=upload_result["storage_path"],
        original_filename=file.filename,
        file_size=upload_result["size"],
        uploaded_by=current_user.id,
    )
    
    db.add(rfp)
    await db.commit()
    await db.refresh(rfp)
    
    # Queue processing task
    process_rfp_task.delay(str(rfp.id))
    
    return rfp


@router.post("/{rfp_id}/reprocess", response_model=RFPResponse)
async def reprocess_rfp(
    rfp_id: UUID,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Re-trigger RFP processing."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    # Queue processing task
    process_rfp_task.delay(str(rfp_id))
    
    return rfp


@router.put("/{rfp_id}", response_model=RFPResponse)
async def update_rfp(
    rfp_id: UUID,
    rfp_data: RFPUpdate,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Update RFP metadata."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    if rfp_data.title:
        rfp.title = rfp_data.title
    if rfp_data.customer_name is not None:
        rfp.customer_name = rfp_data.customer_name
    if rfp_data.due_date:
        rfp.due_date = rfp_data.due_date
    
    await db.commit()
    await db.refresh(rfp)
    
    return rfp


@router.delete("/{rfp_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rfp(
    rfp_id: UUID,
    current_user: User = Depends(require_author),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete RFP."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    # Delete from storage
    storage = get_storage_service()
    try:
        object_name = rfp.storage_path.split("/")[1]
        await storage.delete_file("rfps", object_name)
    except Exception:
        pass  # Ignore storage deletion errors
    
    await db.delete(rfp)
    await db.commit()


@router.get("/{rfp_id}/compliance")
async def get_compliance_summary(
    rfp_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Get compliance summary for RFP."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    processor = get_rfp_processor()
    summary = processor.get_compliance_summary(rfp)
    
    return summary


@router.get("/{rfp_id}/download")
async def download_rfp(
    rfp_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Get download URL for RFP."""
    result = await db.execute(select(RFP).where(RFP.id == rfp_id))
    rfp = result.scalar_one_or_none()
    
    if not rfp:
        raise HTTPException(status_code=404, detail="RFP not found")
    
    storage = get_storage_service()
    object_name = rfp.storage_path.split("/")[1]
    url = await storage.get_presigned_url("rfps", object_name)
    
    return {"download_url": url}
