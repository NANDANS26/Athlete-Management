"""
Athlete Management Platform - Centralized Logging
Provides structured application logging with support for correlation IDs.
"""

import logging
import sys
from backend.app.core.config import settings


def setup_logging():
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(name)s] [corr_id=%(correlation_id)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    class CorrelationFilter(logging.Filter):
        def filter(self, record):
            if not hasattr(record, "correlation_id"):
                record.correlation_id = "system"
            return True

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler.addFilter(CorrelationFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers = [handler]

    # Silence overly verbose third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


logger = logging.getLogger("athlete_management")
