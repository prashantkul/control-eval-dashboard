"""Pub/Sub push webhook endpoint."""

import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException

from ..config import settings
from ..db.connection import Database, get_pool
from ..gcs.client import GCSClient
from ..ingest.inspect import parse_eval_file
from .schemas import PubSubIngestResponse, PubSubPushRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pubsub", tags=["pubsub"])

# Cache for processed message IDs (simple in-memory, consider Redis for production)
_processed_messages: set[str] = set()
MAX_PROCESSED_CACHE = 10000


def verify_push_token(token: Optional[str]) -> bool:
    """Verify the push endpoint token if configured."""
    if not settings.pubsub_verify_token:
        return True  # No verification configured
    return token == settings.pubsub_verify_token


def is_duplicate_message(message_id: str) -> bool:
    """Check if message has already been processed (idempotency)."""
    global _processed_messages

    if message_id in _processed_messages:
        return True

    # Manage cache size
    if len(_processed_messages) >= MAX_PROCESSED_CACHE:
        # Remove oldest half (simple LRU approximation)
        _processed_messages = set(list(_processed_messages)[MAX_PROCESSED_CACHE // 2 :])

    _processed_messages.add(message_id)
    return False


def cleanup_temp_file(file_path: Path) -> None:
    """Clean up temporary downloaded file."""
    try:
        if file_path.exists():
            file_path.unlink()
            logger.debug(f"Cleaned up temp file: {file_path}")
    except Exception as e:
        logger.warning(f"Failed to clean up temp file {file_path}: {e}")


@router.post("/push", response_model=PubSubIngestResponse)
async def handle_pubsub_push(
    request: PubSubPushRequest,
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
    token: Optional[str] = None,  # Query param for simple token verification
):
    """
    Handle Pub/Sub push messages containing GCS file paths to .eval files.

    The endpoint:
    1. Verifies the message authenticity (optional token)
    2. Checks for duplicate messages (idempotency)
    3. Downloads the .eval file from GCS
    4. Parses and ingests into the database
    5. Returns 200 to acknowledge (or 4xx/5xx to NACK)

    Pub/Sub will retry on non-2xx responses.
    """
    message = request.message
    message_id = message.message_id

    logger.info(f"Received Pub/Sub message: {message_id}")

    # Verify authenticity
    if not verify_push_token(token):
        logger.warning(f"Authentication failed for message {message_id}")
        raise HTTPException(status_code=401, detail="Authentication failed")

    # Check for duplicate
    if is_duplicate_message(message_id):
        logger.info(f"Duplicate message ignored: {message_id}")
        return PubSubIngestResponse(
            status="skipped", message_id=message_id, error="Duplicate message"
        )

    # Decode message data
    try:
        data = message.decode_data()
    except Exception as e:
        logger.error(f"Failed to decode message data: {e}")
        raise HTTPException(status_code=400, detail=f"Invalid message data: {e}")

    file_path = data.file_path
    if not file_path:
        logger.error(f"No file path in message {message_id}")
        raise HTTPException(status_code=400, detail="No file path in message")

    # Validate file extension
    if not file_path.endswith(".eval"):
        logger.warning(f"Ignoring non-.eval file: {file_path}")
        return PubSubIngestResponse(
            status="skipped",
            message_id=message_id,
            file_path=file_path,
            error="Not an .eval file",
        )

    db = Database(get_pool())

    # Download from GCS
    gcs_client = GCSClient()
    temp_path = gcs_client.download_to_temp(file_path)
    if not temp_path:
        logger.error(f"Failed to download file: {file_path}")
        raise HTTPException(status_code=500, detail="Failed to download file from GCS")

    try:
        # Parse the eval file
        eval_run = parse_eval_file(temp_path)
        if not eval_run:
            logger.error(f"Failed to parse eval file: {file_path}")
            raise HTTPException(status_code=500, detail="Failed to parse .eval file")

        # Check if already ingested using actual run_id from parsed file
        if await db.run_exists(eval_run.run_id):
            logger.info(f"Run already exists (from parsed file), skipping: {eval_run.run_id}")
            return PubSubIngestResponse(
                status="skipped",
                message_id=message_id,
                file_path=file_path,
                run_id=eval_run.run_id,
                error="Run already ingested",
            )

        # Insert into database
        await db.insert_run(eval_run)
        logger.info(f"Successfully ingested: {eval_run.run_id}")

        return PubSubIngestResponse(
            status="success",
            message_id=message_id,
            file_path=file_path,
            run_id=eval_run.run_id,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to ingest {file_path}: {e}")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")
    finally:
        # Schedule cleanup in background
        background_tasks.add_task(cleanup_temp_file, temp_path)


@router.post("/reingest-all")
async def reingest_all_from_gcs():
    """
    Re-ingest all .eval files from GCS bucket.
    Skips files that are already in the database.
    """
    gcs_client = GCSClient()
    db = Database(get_pool())

    # List all .eval files in the bucket
    eval_files = gcs_client.list_eval_files()
    logger.info(f"Found {len(eval_files)} .eval files in GCS")

    results = {"total": len(eval_files), "ingested": 0, "skipped": 0, "failed": 0}

    for file_path in eval_files:
        try:
            # Download file
            temp_path = gcs_client.download_to_temp(file_path)
            if not temp_path:
                logger.error(f"Failed to download: {file_path}")
                results["failed"] += 1
                continue

            try:
                # Parse the eval file
                eval_run = parse_eval_file(temp_path)
                if not eval_run:
                    logger.error(f"Failed to parse: {file_path}")
                    results["failed"] += 1
                    continue

                # Check if already exists
                if await db.run_exists(eval_run.run_id):
                    logger.info(f"Skipping existing run: {eval_run.run_id}")
                    results["skipped"] += 1
                    continue

                # Insert into database
                await db.insert_run(eval_run)
                logger.info(f"Ingested: {eval_run.run_id}")
                results["ingested"] += 1

            finally:
                # Clean up temp file
                cleanup_temp_file(temp_path)

        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")
            results["failed"] += 1

    return results
