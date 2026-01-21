"""Client for downloading files from Google Cloud Storage."""

import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

from google.cloud import storage
from google.cloud.exceptions import NotFound

from ..config import settings

logger = logging.getLogger(__name__)


class GCSClient:
    """Client for downloading files from Google Cloud Storage."""

    def __init__(
        self, project_id: Optional[str] = None, bucket_name: Optional[str] = None
    ):
        self.project_id = project_id or settings.gcs_project_id
        self.bucket_name = bucket_name or settings.gcs_bucket_name
        self._client: Optional[storage.Client] = None
        self._bucket: Optional[storage.Bucket] = None

    @property
    def client(self) -> storage.Client:
        if self._client is None:
            self._client = storage.Client(project=self.project_id)
        return self._client

    @property
    def bucket(self) -> storage.Bucket:
        if self._bucket is None:
            if not self.bucket_name:
                raise ValueError("GCS bucket name not configured")
            self._bucket = self.client.bucket(self.bucket_name)
        return self._bucket

    def download_to_temp(self, gcs_path: str) -> Optional[Path]:
        """
        Download a file from GCS to a temporary location.

        Args:
            gcs_path: Path within the bucket (e.g., "evals/2024/file.eval")
                      or full gs:// URI

        Returns:
            Path to the downloaded temporary file, or None if download failed.
        """
        # Handle gs:// URIs
        if gcs_path.startswith("gs://"):
            parts = gcs_path.replace("gs://", "").split("/", 1)
            if len(parts) != 2:
                logger.error(f"Invalid GCS path: {gcs_path}")
                return None
            bucket_name, blob_path = parts
            bucket = self.client.bucket(bucket_name)
        else:
            bucket = self.bucket
            blob_path = gcs_path

        blob = bucket.blob(blob_path)

        try:
            # Check file size before download
            blob.reload()
            size_mb = blob.size / (1024 * 1024) if blob.size else 0
            if size_mb > settings.max_file_size_mb:
                logger.error(f"File too large: {gcs_path} ({size_mb:.1f} MB)")
                return None

            # Ensure temp directory exists
            os.makedirs(settings.temp_download_dir, exist_ok=True)

            # Create temp file with .eval extension
            suffix = Path(blob_path).suffix or ".eval"
            temp_file = tempfile.NamedTemporaryFile(
                delete=False, suffix=suffix, dir=settings.temp_download_dir
            )
            temp_path = Path(temp_file.name)
            temp_file.close()

            # Download
            blob.download_to_filename(str(temp_path))
            logger.info(f"Downloaded {gcs_path} to {temp_path}")
            return temp_path

        except NotFound:
            logger.error(f"File not found in GCS: {gcs_path}")
            return None
        except Exception as e:
            logger.error(f"Failed to download {gcs_path}: {e}")
            return None

    def file_exists(self, gcs_path: str) -> bool:
        """Check if a file exists in GCS."""
        if gcs_path.startswith("gs://"):
            parts = gcs_path.replace("gs://", "").split("/", 1)
            if len(parts) != 2:
                return False
            bucket_name, blob_path = parts
            bucket = self.client.bucket(bucket_name)
        else:
            bucket = self.bucket
            blob_path = gcs_path

        blob = bucket.blob(blob_path)
        return blob.exists()

    def list_eval_files(self, prefix: str = "") -> list[str]:
        """
        List all .eval files in the bucket.

        Args:
            prefix: Optional prefix to filter files

        Returns:
            List of gs:// URIs for all .eval files
        """
        try:
            blobs = self.bucket.list_blobs(prefix=prefix)
            eval_files = []
            for blob in blobs:
                if blob.name.endswith(".eval"):
                    eval_files.append(f"gs://{self.bucket_name}/{blob.name}")
            return eval_files
        except Exception as e:
            logger.error(f"Failed to list files in bucket: {e}")
            return []

    def upload_screenshot(self, data: bytes, filename: str) -> Optional[str]:
        """
        Upload a screenshot image to GCS.

        Args:
            data: Image data as bytes
            filename: Filename for the screenshot (e.g., "inference_20250120_123456.png")

        Returns:
            Public URL of the uploaded screenshot, or None if upload failed.
        """
        # Use dedicated screenshots bucket
        if not settings.gcs_screenshots_bucket:
            logger.error("Screenshots bucket not configured (GCS_SCREENSHOTS_BUCKET)")
            return None

        screenshots_bucket = self.client.bucket(settings.gcs_screenshots_bucket)
        blob = screenshots_bucket.blob(filename)

        try:
            blob.upload_from_string(data, content_type="image/png")
            # Make the blob publicly readable
            blob.make_public()
            logger.info(f"Uploaded screenshot to gs://{settings.gcs_screenshots_bucket}/{filename}")
            return blob.public_url
        except Exception as e:
            logger.error(f"Failed to upload screenshot: {e}")
            return None
