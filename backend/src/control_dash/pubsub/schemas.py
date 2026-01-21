"""Pydantic models for Pub/Sub push message format."""

import base64
import json
from typing import Optional

from pydantic import BaseModel, Field


class PubSubMessageData(BaseModel):
    """The data payload within a Pub/Sub message."""

    # GCS notification fields
    bucket: Optional[str] = None
    name: Optional[str] = None  # Object path within bucket

    # Alternative: custom message with explicit path
    gcs_path: Optional[str] = None  # Full gs:// URI or bucket-relative path

    # Additional metadata
    content_type: Optional[str] = Field(None, alias="contentType")
    size: Optional[str] = None

    @property
    def file_path(self) -> Optional[str]:
        """Get the file path, handling both GCS notifications and custom messages."""
        if self.gcs_path:
            return self.gcs_path
        if self.bucket and self.name:
            return f"gs://{self.bucket}/{self.name}"
        return None


class PubSubMessage(BaseModel):
    """The message object within a push request."""

    data: str  # Base64-encoded message data
    message_id: str = Field(alias="messageId")
    publish_time: str = Field(alias="publishTime")
    attributes: dict = Field(default_factory=dict)

    def decode_data(self) -> PubSubMessageData:
        """Decode the base64 data and parse as JSON."""
        decoded = base64.b64decode(self.data).decode("utf-8")
        data_dict = json.loads(decoded)
        return PubSubMessageData(**data_dict)


class PubSubPushRequest(BaseModel):
    """The full push request from Pub/Sub."""

    message: PubSubMessage
    subscription: str


class PubSubIngestResponse(BaseModel):
    """Response from the Pub/Sub webhook."""

    status: str  # "success", "skipped", "error"
    message_id: str
    file_path: Optional[str] = None
    run_id: Optional[str] = None
    error: Optional[str] = None
