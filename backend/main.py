"""DevFlow FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from loguru import logger

from backend.config import settings
from backend.database import Database
from backend.routers import linkedin as linkedin_router
from backend.routers import pipeline as pipeline_router

db = Database(settings.DATABASE_PATH)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("DevFlow API starting up...")
    await db.init()

    # Ensure runtime directories exist
    Path(settings.PROJECTS_BASE_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.CAPTURES_DIR).mkdir(parents=True, exist_ok=True)

    logger.info(f"Projects dir: {settings.PROJECTS_BASE_DIR}")
    logger.info(f"Captures dir: {settings.CAPTURES_DIR}")
    logger.info("DevFlow API ready")
    yield
    logger.info("DevFlow API shutting down")


app = FastAPI(
    title="DevFlow API",
    description="Autonomous AI engineering pipeline — idea to LinkedIn in one click",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(pipeline_router.router)
app.include_router(linkedin_router.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "devflow-api"}


@app.get("/api/config")
async def get_config():
    """Return non-sensitive config for the frontend."""
    return {
        "github_username": settings.GITHUB_USERNAME,
        "max_fix_attempts": settings.MAX_FIX_ATTEMPTS,
        "projects_base_dir": settings.PROJECTS_BASE_DIR,
    }


# Serve frontend build in production (when dist/ exists)
_dist = Path(__file__).parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="frontend")
