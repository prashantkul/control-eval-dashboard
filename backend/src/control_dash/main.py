import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .config import settings
from .db.connection import close_db, init_db
from .pubsub.routes import router as pubsub_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database pool...")

    if not settings.database_url:
        raise RuntimeError("DATABASE_URL environment variable is required")

    await init_db(
        database_url=settings.database_url,
        min_size=settings.db_pool_min,
        max_size=settings.db_pool_max,
    )

    # Ensure temp download directory exists for GCS downloads
    os.makedirs(settings.temp_download_dir, exist_ok=True)

    yield

    logger.info("Closing database pool...")
    await close_db()


app = FastAPI(
    title="Control Eval Dashboard",
    description="API for visualizing Pareto frontiers from AI control evaluations",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(pubsub_router)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
