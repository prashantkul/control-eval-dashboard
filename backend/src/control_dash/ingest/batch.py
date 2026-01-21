import logging
from pathlib import Path

from ..db.connection import Database, get_pool
from ..models.schemas import IngestStats
from .inspect import parse_eval_file

logger = logging.getLogger(__name__)


async def ingest_directory(
    logs_dir: Path, recursive: bool = True, skip_existing: bool = True
) -> IngestStats:
    """Ingest all .eval files from directory."""
    db = Database(get_pool())

    pattern = "**/*.eval" if recursive else "*.eval"
    eval_files = list(logs_dir.glob(pattern))

    stats = IngestStats(total=len(eval_files), ingested=0, skipped=0, failed=0)

    for eval_path in eval_files:
        run_id = eval_path.stem

        if skip_existing and await db.run_exists(run_id):
            stats.skipped += 1
            logger.debug(f"Skipping existing run: {run_id}")
            continue

        if run := parse_eval_file(eval_path):
            try:
                await db.insert_run(run)
                stats.ingested += 1
                logger.info(f"Ingested: {run_id}")
            except Exception as e:
                logger.error(f"Failed to insert {run_id}: {e}")
                stats.failed += 1
        else:
            stats.failed += 1

    return stats


async def ingest_single_file(eval_path: Path, skip_existing: bool = True) -> bool:
    """Ingest a single .eval file."""
    db = Database(get_pool())

    if skip_existing and await db.run_exists(eval_path.stem):
        logger.debug(f"Skipping existing run: {eval_path.stem}")
        return False

    if run := parse_eval_file(eval_path):
        try:
            await db.insert_run(run)
            logger.info(f"Ingested: {run.run_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to insert {run.run_id}: {e}")
            return False

    return False
