"""
Athlete Management Platform - FastAPI Application Entry Point
Modular Monolith Backend Foundation.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError

from backend.app.core.config import settings
from backend.app.core.logging import setup_logging, logger
from backend.app.core.middleware import CorrelationIdMiddleware
from backend.app.core.exceptions import (
    AppException,
    app_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from backend.app.database.session import check_db_health, engine
from backend.app.api.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup sequence
    setup_logging()
    logger.info(f"Starting {settings.APP_NAME} in [{settings.ENVIRONMENT}] environment")
    
    # Verify database connection
    db_status = check_db_health()
    if db_status.get("connected"):
        logger.info("PostgreSQL database connection verified successfully")
    else:
        logger.warning(f"PostgreSQL connection check failed during startup: {db_status.get('error')}")

    yield

    # Shutdown sequence
    logger.info("Shutting down database connection pool...")
    engine.dispose()
    logger.info("Application shutdown complete.")


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description="Comprehensive Sports Intelligence, Athlete Management, and Talent Scouting API",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 1. Request Correlation Middleware
    app.add_middleware(CorrelationIdMiddleware)

    # 2. CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 3. Global Exception Handlers
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # 4. Mount API Routes
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", tags=["Root"])
    def root():
        return {
            "name": settings.APP_NAME,
            "version": "1.0.0",
            "docs": "/docs",
            "api_prefix": settings.API_V1_PREFIX,
        }

    return app


app = create_application()
