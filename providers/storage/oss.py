from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import oss2  # type: ignore

from .base import StorageProvider


class OSSStorage(StorageProvider):
    def __init__(
        self,
        endpoint: str,
        bucket_name: str,
        access_key_id: str,
        access_key_secret: str,
        prefix: str = "",
    ) -> None:
        auth = oss2.Auth(access_key_id, access_key_secret)
        self._bucket = oss2.Bucket(auth, endpoint, bucket_name)
        self._prefix = prefix.rstrip("/")

    def _full_key(self, key: str) -> str:
        if not self._prefix:
            return key.lstrip("/")
        return f"{self._prefix}/{key.lstrip('/') }"

    def put(self, local_path: Path, key: str, content_type: Optional[str] = None) -> str:
        object_key = self._full_key(key)
        file_size = local_path.stat().st_size
        
        print(f"[OSS] ⬆️ 上传文件到OSS: {local_path} -> {object_key}")
        print(f"[OSS] 📊 文件大小: {file_size / 1024 / 1024:.2f} MB")

        # Use multipart for files >= 10MB
        multipart_threshold = 10 * 1024 * 1024
        part_size = 10 * 1024 * 1024

        if file_size < multipart_threshold:
            print(f"[OSS] 🚀 使用单文件上传")
            with local_path.open("rb") as f:
                headers = {"Content-Type": content_type} if content_type else None
                result = self._bucket.put_object(object_key, f, headers=headers)
                print(f"[OSS] ✅ 上传成功: {result.status}")
        else:
            print(f"[OSS] 🔄 使用分块上传")
            # Multipart upload with retries
            upload_id = self._bucket.init_multipart_upload(object_key).upload_id
            parts = []
            part_count = int(math.ceil(file_size / float(part_size)))
            with local_path.open("rb") as f:
                for i in range(part_count):
                    part_number = i + 1
                    start = i * part_size
                    end = min(start + part_size, file_size)
                    length = end - start
                    f.seek(start)
                    result = self._bucket.upload_part(object_key, upload_id, part_number, f.read(length))
                    parts.append(oss2.models.PartInfo(part_number, result.etag))
                    print(f"[OSS] 📦 上传分块 {part_number}/{part_count}")
            self._bucket.complete_multipart_upload(object_key, upload_id, parts)
            print(f"[OSS] ✅ 分块上传完成")

        return object_key

    def get_presigned_url(self, key: str, expires_in_seconds: int = 24 * 3600) -> str:
        object_key = self._full_key(key)
        url = self._bucket.sign_url("GET", object_key, expires_in_seconds)
        print(f"[OSS] 🔗 生成访问URL: {url}")
        print(f"[OSS] ⏰ URL有效期: {expires_in_seconds//3600} 小时")
        print(f"[OSS] 🗂️ Object Key: {object_key}")
        
        # Verify object exists
        try:
            if self._bucket.object_exists(object_key):
                print(f"[OSS] ✅ 文件存在确认")
            else:
                print(f"[OSS] ❌ 文件不存在!")
        except Exception as e:
            print(f"[OSS] ⚠️ 检查文件存在时出错: {e}")
            
        return url

    def head(self, key: str) -> dict:
        object_key = self._full_key(key)
        h = self._bucket.head_object(object_key)
        return {
            "etag": getattr(h, "etag", None),
            "content_length": getattr(h, "content_length", None),
            "content_type": getattr(h, "content_type", None),
        }

    def exists(self, key: str) -> bool:
        object_key = self._full_key(key)
        return self._bucket.object_exists(object_key)


