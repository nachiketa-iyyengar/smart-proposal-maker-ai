"""MinIO/S3 storage service."""

import io
from typing import Optional
from uuid import uuid4

from minio import Minio
from minio.error import S3Error

from app.core.config import get_settings

settings = get_settings()


class StorageService:
    """Service for interacting with MinIO/S3 storage."""
    
    def __init__(self):
        self.client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self.buckets = settings.minio_buckets
        self._ensure_buckets_exist()
    
    def _ensure_buckets_exist(self):
        """Ensure all required buckets exist."""
        for bucket_name in self.buckets.values():
            if not self.client.bucket_exists(bucket_name):
                self.client.make_bucket(bucket_name)
    
    def _generate_object_name(self, original_filename: str) -> str:
        """Generate a unique object name."""
        ext = original_filename.rsplit(".", 1)[-1] if "." in original_filename else ""
        return f"{uuid4()}.{ext}" if ext else str(uuid4())
    
    async def upload_file(
        self,
        bucket_type: str,
        file_data: bytes,
        original_filename: str,
        content_type: Optional[str] = None,
    ) -> dict:
        """Upload a file to storage.
        
        Args:
            bucket_type: One of 'templates', 'rfps', 'proposals', 'references', 'exports'
            file_data: File bytes
            original_filename: Original filename
            content_type: MIME type
            
        Returns:
            dict with object_name, storage_path, and size
        """
        bucket_name = self.buckets.get(bucket_type)
        if not bucket_name:
            raise ValueError(f"Invalid bucket type: {bucket_type}")
        
        object_name = self._generate_object_name(original_filename)
        
        # Upload
        self.client.put_object(
            bucket_name=bucket_name,
            object_name=object_name,
            data=io.BytesIO(file_data),
            length=len(file_data),
            content_type=content_type or "application/octet-stream",
        )
        
        return {
            "object_name": object_name,
            "storage_path": f"{bucket_name}/{object_name}",
            "size": len(file_data),
        }
    
    async def download_file(self, bucket_type: str, object_name: str) -> bytes:
        """Download a file from storage."""
        bucket_name = self.buckets.get(bucket_type)
        if not bucket_name:
            raise ValueError(f"Invalid bucket type: {bucket_type}")
        
        response = self.client.get_object(bucket_name, object_name)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()
    
    async def delete_file(self, bucket_type: str, object_name: str) -> bool:
        """Delete a file from storage."""
        bucket_name = self.buckets.get(bucket_type)
        if not bucket_name:
            raise ValueError(f"Invalid bucket type: {bucket_type}")
        
        try:
            self.client.remove_object(bucket_name, object_name)
            return True
        except S3Error:
            return False
    
    async def get_presigned_url(
        self,
        bucket_type: str,
        object_name: str,
        expires: int = 3600,
    ) -> str:
        """Get a presigned URL for temporary access."""
        bucket_name = self.buckets.get(bucket_type)
        if not bucket_name:
            raise ValueError(f"Invalid bucket type: {bucket_type}")
        
        return self.client.presigned_get_object(bucket_name, object_name, expires=expires)
    
    async def file_exists(self, bucket_type: str, object_name: str) -> bool:
        """Check if a file exists."""
        bucket_name = self.buckets.get(bucket_type)
        if not bucket_name:
            return False
        
        try:
            self.client.stat_object(bucket_name, object_name)
            return True
        except S3Error:
            return False


# Singleton instance
_storage_service: Optional[StorageService] = None


def get_storage_service() -> StorageService:
    """Get storage service singleton."""
    global _storage_service
    if _storage_service is None:
        _storage_service = StorageService()
    return _storage_service
