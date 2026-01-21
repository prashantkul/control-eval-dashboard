import argparse
import asyncio
import logging
import sys
from pathlib import Path

import uvicorn

from .config import settings
from .db.connection import close_db, init_db
from .ingest.batch import ingest_directory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def cmd_serve(args: argparse.Namespace) -> None:
    """Start the API server."""
    uvicorn.run(
        "control_dash.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


async def _run_ingest(args: argparse.Namespace) -> None:
    """Async helper to run ingestion."""
    database_url = args.database_url or settings.database_url
    if not database_url:
        logger.error("DATABASE_URL environment variable or --database-url argument is required")
        sys.exit(1)

    await init_db(
        database_url=database_url,
        min_size=1,
        max_size=5,
    )

    try:
        path = Path(args.path)

        if not path.exists():
            logger.error(f"Path does not exist: {path}")
            sys.exit(1)

        if not path.is_dir():
            logger.error(f"Path is not a directory: {path}")
            sys.exit(1)

        stats = await ingest_directory(
            path, recursive=args.recursive, skip_existing=not args.force
        )

        logger.info("Ingestion complete:")
        logger.info(f"  Total files: {stats.total}")
        logger.info(f"  Ingested: {stats.ingested}")
        logger.info(f"  Skipped: {stats.skipped}")
        logger.info(f"  Failed: {stats.failed}")
    finally:
        await close_db()


def cmd_ingest(args: argparse.Namespace) -> None:
    """Ingest .eval files from a directory."""
    asyncio.run(_run_ingest(args))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Control Eval Dashboard CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="PostgreSQL database URL (default: from DATABASE_URL env var)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    serve_parser = subparsers.add_parser("serve", help="Start the API server")
    serve_parser.add_argument(
        "--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)"
    )
    serve_parser.add_argument(
        "--port", type=int, default=8000, help="Port to bind to (default: 8000)"
    )
    serve_parser.add_argument(
        "--reload", action="store_true", help="Enable auto-reload for development"
    )
    serve_parser.set_defaults(func=cmd_serve)

    ingest_parser = subparsers.add_parser(
        "ingest", help="Ingest .eval files from a directory"
    )
    ingest_parser.add_argument("path", help="Path to directory containing .eval files")
    ingest_parser.add_argument(
        "--recursive", "-r", action="store_true", help="Search recursively"
    )
    ingest_parser.add_argument(
        "--force", "-f", action="store_true", help="Re-ingest existing runs"
    )
    ingest_parser.set_defaults(func=cmd_ingest)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
