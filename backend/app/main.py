from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.api import api_router
from app.db.session import engine, Base, AsyncSessionLocal
from app.db.init_db import init_db_data

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up FastAPI application...")
    # Create tables automatically if needed
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema verified.")

    # Initialize seed data
    async with AsyncSessionLocal() as session:
        await init_db_data(session)
    logger.info("Seed data verified.")

    yield
    logger.info("Shutting down application...")
    await engine.dispose()


_is_production = settings.ENVIRONMENT.lower() == "production"

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=None if _is_production else f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if _is_production else f"{settings.API_V1_STR}/docs",
    redoc_url=None if _is_production else f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
async def health_check():
    return {
        "status": "online",
        "service": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "language": "am",
    }


@app.get("/", tags=["System"])
async def root():
    response: dict = {
        "message": "እንኳን ወደ የሊቃውንትና ባለሙያዎች የጥያቄና መልስ መድረክ በደህና መጡ",
    }
    if not _is_production:
        response["docs"] = f"{settings.API_V1_STR}/docs"
    return response


# Include V1 API
app.include_router(api_router, prefix=settings.API_V1_STR)

