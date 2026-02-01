"""Celery tasks for SharePoint operations."""

import asyncio
import logging
from uuid import UUID

from app.models.database import AsyncSessionLocal
from app.models.models import SharePointSync
from app.services.sharepoint import get_sharepoint_service
from app.services.storage import get_storage_service
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3)
def sync_from_sharepoint_task(
    self,
    folder_path: str,
    file_types: list = None,
) -> dict:
    """Sync files from SharePoint to local storage.
    
    Args:
        folder_path: SharePoint folder path
        file_types: List of file extensions to sync
    """
    async def _sync():
        try:
            sharepoint = get_sharepoint_service()
            
            if not sharepoint.is_configured():
                return {
                    "status": "skipped",
                    "reason": "SharePoint not configured",
                }
            
            synced = await sharepoint.sync_from_sharepoint(
                folder_path=folder_path,
                file_types=file_types,
            )
            
            return {
                "status": "success",
                "files_synced": len(synced),
                "files": synced,
            }
            
        except Exception as e:
            logger.error(f"SharePoint sync failed: {e}")
            raise self.retry(countdown=300, exc=e)
    
    return asyncio.run(_sync())


@celery_app.task(bind=True, max_retries=2)
def export_to_sharepoint_task(
    self,
    entity_type: str,
    entity_id: str,
    file_path: str,
    folder_path: str = "Proposals/Generated",
) -> dict:
    """Export a file to SharePoint.
    
    Args:
        entity_type: Type of entity (proposal, template, etc.)
        entity_id: UUID of the entity
        file_path: Storage path of the file
        folder_path: Target folder in SharePoint
    """
    async def _export():
        async with AsyncSessionLocal() as session:
            try:
                sharepoint = get_sharepoint_service()
                storage = get_storage_service()
                
                if not sharepoint.is_configured():
                    return {
                        "status": "skipped",
                        "reason": "SharePoint not configured",
                    }
                
                # Download from storage
                bucket_type, object_name = file_path.split("/", 1)
                file_bytes = await storage.download_file(bucket_type, object_name)
                
                # Extract filename
                filename = object_name.split("/")[-1]
                
                # Upload to SharePoint
                result = await sharepoint.upload_file(
                    file_bytes=file_bytes,
                    filename=filename,
                    folder_path=folder_path,
                )
                
                # Record sync
                sync_record = SharePointSync(
                    entity_type=entity_type,
                    entity_id=entity_id,
                    sharepoint_site_id=sharepoint.site_id or "default",
                    sharepoint_drive_id=result["drive_id"],
                    sharepoint_item_id=result["item_id"],
                    sharepoint_url=result["sharepoint_url"],
                    sync_status="synced",
                )
                session.add(sync_record)
                await session.commit()
                
                return {
                    "status": "success",
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "sharepoint_url": result["sharepoint_url"],
                }
                
            except Exception as e:
                await session.rollback()
                logger.error(f"SharePoint export failed: {e}")
                raise self.retry(countdown=120, exc=e)
    
    return asyncio.run(_export())
