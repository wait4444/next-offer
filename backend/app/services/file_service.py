"""
MinIO 文件存储服务
"""
import io
import uuid
from pathlib import Path
from minio import Minio
from minio.error import S3Error
from loguru import logger
from app.core.config import settings


class FileService:
    def __init__(self):
        self.client = Minio(
            endpoint=settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self._ensure_buckets()

    def _ensure_buckets(self):
        """确保必要的存储桶存在"""
        for bucket in [settings.minio_bucket_resumes, settings.minio_bucket_audios]:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"创建MinIO存储桶: {bucket}")
            except S3Error as e:
                logger.error(f"MinIO存储桶检查失败: {e}")

    def upload_file(
        self,
        file_data: bytes,
        filename: str,
        content_type: str,
        bucket: str,
        folder: str = "",
    ) -> str:
        """上传文件，返回存储路径"""
        ext = Path(filename).suffix
        unique_name = f"{folder}/{uuid.uuid4().hex}{ext}" if folder else f"{uuid.uuid4().hex}{ext}"
        self.client.put_object(
            bucket_name=bucket,
            object_name=unique_name,
            data=io.BytesIO(file_data),
            length=len(file_data),
            content_type=content_type,
        )
        logger.info(f"文件上传成功: {bucket}/{unique_name}")
        return f"{bucket}/{unique_name}"

    def get_file(self, storage_path: str) -> bytes:
        """下载文件"""
        bucket, object_name = storage_path.split("/", 1)
        response = self.client.get_object(bucket, object_name)
        data = response.read()
        response.close()
        return data

    def get_presigned_url(self, storage_path: str, expires_hours: int = 2) -> str:
        """生成预签名下载URL"""
        from datetime import timedelta
        bucket, object_name = storage_path.split("/", 1)
        url = self.client.presigned_get_object(
            bucket, object_name, expires=timedelta(hours=expires_hours)
        )
        return url

    def delete_file(self, storage_path: str):
        """删除文件"""
        bucket, object_name = storage_path.split("/", 1)
        self.client.remove_object(bucket, object_name)


file_service = FileService()
