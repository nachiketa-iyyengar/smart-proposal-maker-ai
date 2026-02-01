"""SharePoint integration service using Microsoft Graph API."""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class SharePointService:
    """Service for SharePoint integration.
    
    This service handles:
    - Authentication with Microsoft Graph API
    - Uploading proposals to SharePoint
    - Downloading reference content from SharePoint
    - Syncing document libraries
    """
    
    def __init__(self):
        self.client_id = settings.azure_client_id
        self.client_secret = settings.azure_client_secret
        self.tenant_id = settings.azure_tenant_id
        self.site_id = settings.sharepoint_site_id
        
        self._access_token: Optional[str] = None
        self._token_expires: Optional[float] = None
    
    def is_configured(self) -> bool:
        """Check if SharePoint is configured."""
        return all([
            self.client_id,
            self.client_secret,
            self.tenant_id,
        ])
    
    async def _get_access_token(self) -> str:
        """Get Microsoft Graph access token."""
        import httpx
        
        if self._access_token and self._token_expires and self._token_expires > time.time():
            return self._access_token
        
        url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        
        data = {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "scope": "https://graph.microsoft.com/.default",
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, data=data)
            response.raise_for_status()
            
            result = response.json()
            self._access_token = result["access_token"]
            self._token_expires = time.time() + result["expires_in"] - 300  # 5 min buffer
            
            return self._access_token
    
    async def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        folder_path: Optional[str] = None,
        drive_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Upload a file to SharePoint.
        
        Args:
            file_bytes: File content
            filename: Target filename
            folder_path: Folder path within the drive
            drive_id: SharePoint drive ID (default library if not specified)
            
        Returns:
            Dict with sharepoint_url, item_id, etc.
        """
        import httpx
        
        if not self.is_configured():
            raise ValueError("SharePoint not configured")
        
        token = await self._get_access_token()
        
        # Build upload URL
        if drive_id:
            base_url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}"
        else:
            base_url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive"
        
        path = f"/{folder_path}/{filename}" if folder_path else f"/{filename}"
        upload_url = f"{base_url}/root:{path}:/content"
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.put(
                upload_url,
                headers=headers,
                content=file_bytes,
            )
            response.raise_for_status()
            
            result = response.json()
            
            return {
                "item_id": result["id"],
                "drive_id": drive_id or result.get("parentReference", {}).get("driveId"),
                "sharepoint_url": result.get("webUrl"),
                "filename": result["name"],
                "size": result["size"],
            }
    
    async def download_file(
        self,
        item_id: str,
        drive_id: Optional[str] = None,
    ) -> bytes:
        """Download a file from SharePoint.
        
        Args:
            item_id: SharePoint item ID
            drive_id: Drive ID
            
        Returns:
            File bytes
        """
        import httpx
        
        if not self.is_configured():
            raise ValueError("SharePoint not configured")
        
        token = await self._get_access_token()
        
        if drive_id:
            url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{item_id}/content"
        else:
            url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive/items/{item_id}/content"
        
        headers = {"Authorization": f"Bearer {token}"}
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, follow_redirects=True)
            response.raise_for_status()
            return response.content
    
    async def list_files(
        self,
        folder_path: Optional[str] = None,
        drive_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List files in a SharePoint folder.
        
        Args:
            folder_path: Folder path
            drive_id: Drive ID
            
        Returns:
            List of file metadata
        """
        import httpx
        
        if not self.is_configured():
            raise ValueError("SharePoint not configured")
        
        token = await self._get_access_token()
        
        if drive_id:
            base_url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}"
        else:
            base_url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive"
        
        if folder_path:
            url = f"{base_url}/root:/{folder_path}:/children"
        else:
            url = f"{base_url}/root/children"
        
        headers = {"Authorization": f"Bearer {token}"}
        
        files = []
        async with httpx.AsyncClient() as client:
            while url:
                response = await client.get(url, headers=headers)
                response.raise_for_status()
                
                result = response.json()
                
                for item in result.get("value", []):
                    files.append({
                        "id": item["id"],
                        "name": item["name"],
                        "size": item.get("size"),
                        "web_url": item.get("webUrl"),
                        "created": item.get("createdDateTime"),
                        "modified": item.get("lastModifiedDateTime"),
                        "is_folder": "folder" in item,
                    })
                
                # Pagination
                url = result.get("@odata.nextLink")
        
        return files
    
    async def sync_from_sharepoint(
        self,
        folder_path: str,
        file_types: Optional[List[str]] = None,
        drive_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Sync files from SharePoint to local storage.
        
        Used for sourcing reference content from SharePoint.
        
        Args:
            folder_path: Source folder in SharePoint
            file_types: Filter by file extensions (e.g., [".pdf", ".docx"])
            drive_id: Drive ID
            
        Returns:
            List of synced file metadata
        """
        from app.services.storage import get_storage_service
        
        storage = get_storage_service()
        
        # List files
        files = await self.list_files(folder_path, drive_id)
        
        synced = []
        for file_info in files:
            if file_info["is_folder"]:
                continue
            
            # Filter by type
            if file_types:
                ext = file_info["name"].rsplit(".", 1)[-1].lower()
                if f".{ext}" not in file_types:
                    continue
            
            try:
                # Download
                file_bytes = await self.download_file(file_info["id"], drive_id)
                
                # Upload to MinIO
                result = await storage.upload_file(
                    bucket_type="references",
                    file_data=file_bytes,
                    original_filename=file_info["name"],
                )
                
                synced.append({
                    "sharepoint_id": file_info["id"],
                    "filename": file_info["name"],
                    "storage_path": result["storage_path"],
                    "size": file_info["size"],
                    "modified": file_info["modified"],
                })
                
            except Exception as e:
                logger.error(f"Failed to sync {file_info['name']}: {e}")
        
        return synced
    
    async def export_proposal(
        self,
        proposal_id: UUID,
        file_bytes: bytes,
        filename: str,
        folder_path: str = "Proposals/Generated",
    ) -> Dict[str, Any]:
        """Export a proposal to SharePoint.
        
        Args:
            proposal_id: Proposal ID
            file_bytes: Proposal file content
            filename: Target filename
            folder_path: Target folder in SharePoint
            
        Returns:
            SharePoint file metadata
        """
        # Ensure folder exists (create if needed)
        await self._ensure_folder_exists(folder_path)
        
        # Upload
        result = await self.upload_file(file_bytes, filename, folder_path)
        
        logger.info(
            f"Proposal {proposal_id} exported to SharePoint: {result['sharepoint_url']}"
        )
        
        return result
    
    async def _ensure_folder_exists(self, folder_path: str) -> None:
        """Ensure a folder path exists in SharePoint."""
        import httpx
        
        if not self.is_configured():
            return
        
        token = await self._get_access_token()
        
        # Simple approach: try to create each level
        parts = folder_path.strip("/").split("/")
        current_path = ""
        
        for part in parts:
            current_path = f"{current_path}/{part}" if current_path else part
            
            url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive/root:/{current_path}"
            headers = {"Authorization": f"Bearer {token}"}
            
            async with httpx.AsyncClient() as client:
                # Check if exists
                response = await client.get(url, headers=headers)
                
                if response.status_code == 404:
                    # Create folder
                    parent_path = "/".join(parts[:parts.index(part)])
                    if parent_path:
                        create_url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive/root:/{parent_path}:/children"
                    else:
                        create_url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive/root/children"
                    
                    body = {
                        "name": part,
                        "folder": {},
                        "@microsoft.graph.conflictBehavior": "rename",
                    }
                    
                    await client.post(
                        create_url,
                        headers={**headers, "Content-Type": "application/json"},
                        json=body,
                    )


import time


# Singleton instance
_sharepoint_service: Optional[SharePointService] = None


def get_sharepoint_service() -> SharePointService:
    """Get SharePoint service singleton."""
    global _sharepoint_service
    if _sharepoint_service is None:
        _sharepoint_service = SharePointService()
    return _sharepoint_service
