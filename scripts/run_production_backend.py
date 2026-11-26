#!/usr/bin/env python3
"""
Athlete Management Platform - Native Production Backend Launcher

Runs the FastAPI backend via Uvicorn in production mode without containerization.
Enforces migration pre-flight checks before spawning workers.
"""

import sys
import os
import argparse
import multiprocessing
import logging
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from backend.app.core.config import settings
from backend.app.cli.migrate import check_preflight_database, get_alembic_config, run_check

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("athlete_management.production_launcher")


def main():
    parser = argparse.ArgumentParser(description="Athlete Management Production Backend Launcher")
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"), help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", 8000)), help="Bind port (default: 8000)")
    default_workers = min(max(multiprocessing.cpu_count() // 2, 2), 4)
    parser.add_argument(
        "--workers",
        type=int,
        default=int(os.getenv("WEB_CONCURRENCY", default_workers)),
        help=f"Number of worker processes (default: {default_workers})",
    )
    parser.add_argument(
        "--skip-migration-check",
        action="store_true",
        help="Skip database migration verification before worker startup",
    )
    parser.add_argument(
        "--log-level",
        default=os.getenv("LOG_LEVEL", "info").lower(),
        choices=["debug", "info", "warning", "error", "critical"],
        help="Uvicorn log level",
    )
    args = parser.parse_args()

    logger.info("=" * 70)
    logger.info("ATHLETE MANAGEMENT PLATFORM - PRODUCTION BACKEND STARTUP")
    logger.info(f"Target Environment : {settings.ENVIRONMENT}")
    logger.info(f"Bind Address       : {args.host}:{args.port}")
    logger.info(f"Worker Count       : {args.workers}")
    logger.info(f"Structured Logging : {settings.LOG_FORMAT}")
    logger.info(f"Metrics Enabled    : {settings.METRICS_ENABLED}")
    logger.info("=" * 70)

    # Pre-flight: Database connectivity and migration status
    if not args.skip_migration_check:
        logger.info("Verifying database connectivity and schema revisions...")
        if not check_preflight_database():
            logger.critical("Database pre-flight check failed! Aborting startup.")
            sys.exit(1)

        cfg = get_alembic_config()
        if run_check(cfg) != 0:
            logger.critical(
                "Database migrations are pending! Run 'python scripts/migrate.py --upgrade' before starting."
            )
            sys.exit(1)
        logger.info("Database verification successful. All migrations are applied.")

    import uvicorn

    logger.info(f"Launching Uvicorn production server on {args.host}:{args.port} with {args.workers} workers...")
    uvicorn.run(
        "backend.app.main:app",
        host=args.host,
        port=args.port,
        workers=args.workers,
        log_level=args.log_level,
        access_log=True,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
