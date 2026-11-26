"""
Athlete Management Platform - Native Database Migration CLI Runner

Explicit out-of-process migration management.
Ensures zero auto-migrations in multi-worker ASGI processes.
"""

import sys
import os
import argparse
import logging
from pathlib import Path

# Add backend and project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, text
from alembic.config import Config
from alembic import command
from alembic.script import ScriptDirectory
from alembic.migration import MigrationContext

from backend.app.core.config import settings

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("athlete_management.migrate")


def get_alembic_config() -> Config:
    """Build robust Alembic Config object with verified paths."""
    ini_path = BACKEND_DIR / "alembic.ini"
    migrations_dir = BACKEND_DIR / "app" / "database" / "migrations"

    if not ini_path.is_file():
        raise FileNotFoundError(f"Alembic configuration file not found at {ini_path}")
    if not migrations_dir.is_dir():
        raise FileNotFoundError(f"Migrations directory not found at {migrations_dir}")

    alembic_cfg = Config(str(ini_path))
    alembic_cfg.set_main_option("script_location", str(migrations_dir))
    alembic_cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
    return alembic_cfg


def check_preflight_database() -> bool:
    """Pre-flight database connectivity verification before running migrations."""
    logger.info("Executing database pre-flight connectivity check...")
    try:
        engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            if result == 1:
                logger.info("Pre-flight database connectivity check passed (SELECT 1 succeeded).")
                return True
        logger.error("Pre-flight database connectivity check failed: Unexpected result.")
        return False
    except Exception as e:
        logger.error(f"Pre-flight database connectivity check failed: {e}")
        return False


def get_migration_status(alembic_cfg: Config):
    """Retrieve current database revision and script head revision."""
    script = ScriptDirectory.from_config(alembic_cfg)
    head_rev = script.get_current_head()

    engine = create_engine(settings.DATABASE_URL)
    with engine.connect() as conn:
        context = MigrationContext.configure(conn)
        current_rev = context.get_current_revision()

    return current_rev, head_rev


def run_check(alembic_cfg: Config) -> int:
    """Check whether database schema matches Alembic head revision."""
    current_rev, head_rev = get_migration_status(alembic_cfg)
    logger.info(f"Current DB revision: {current_rev or 'None (empty/untracked)'}")
    logger.info(f"Latest head revision: {head_rev}")

    if current_rev == head_rev and head_rev is not None:
        logger.info("SUCCESS: Database schema is completely up to date.")
        return 0
    else:
        logger.warning(
            f"PENDING MIGRATIONS: Database is at {current_rev}, but head is at {head_rev}."
        )
        return 1


def run_upgrade(alembic_cfg: Config, revision: str = "head", dry_run: bool = False) -> int:
    """Execute migration upgrade."""
    current_rev, head_rev = get_migration_status(alembic_cfg)
    logger.info(f"Starting migration upgrade. Target revision: {revision}")
    logger.info(f"Current database state: {current_rev or 'None'}")

    if dry_run:
        logger.info("--- DRY-RUN MODE: Emitting SQL statements without database execution ---")
        command.upgrade(alembic_cfg, revision, sql=True)
        logger.info("--- DRY-RUN MODE: Complete ---")
        return 0

    command.upgrade(alembic_cfg, revision)
    new_rev, _ = get_migration_status(alembic_cfg)
    logger.info(f"SUCCESS: Upgraded database schema to revision {new_rev}.")
    return 0


def run_downgrade(alembic_cfg: Config, revision: str) -> int:
    """Execute migration downgrade."""
    current_rev, _ = get_migration_status(alembic_cfg)
    logger.warning(f"Reverting database schema from {current_rev} to {revision}...")
    command.downgrade(alembic_cfg, revision)
    new_rev, _ = get_migration_status(alembic_cfg)
    logger.info(f"SUCCESS: Downgraded database schema to revision {new_rev}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Athlete Management Platform - Native Database Migration CLI Runner"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--upgrade",
        nargs="?",
        const="head",
        default="head",
        metavar="REVISION",
        help="Upgrade database schema to target revision (default: head)",
    )
    group.add_argument(
        "--check",
        action="store_true",
        help="Verify if database schema is at head revision (exits 0 if up-to-date, 1 if pending)",
    )
    group.add_argument(
        "--downgrade",
        metavar="REVISION",
        help="Downgrade database schema to target revision",
    )
    group.add_argument(
        "--current",
        action="store_true",
        help="Display current database revision and exit",
    )
    group.add_argument(
        "--heads",
        action="store_true",
        help="Display latest available head revisions and exit",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Emit SQL statements without executing against the database",
    )
    parser.add_argument(
        "--skip-preflight",
        action="store_true",
        help="Skip pre-flight database connectivity check",
    )

    args = parser.parse_args()

    # Pre-flight check
    if not args.skip_preflight and not args.dry_run:
        if not check_preflight_database():
            logger.error("Pre-flight check failed. Aborting migration operation.")
            return 1

    try:
        cfg = get_alembic_config()

        if args.check:
            return run_check(cfg)

        if args.current:
            cur, _ = get_migration_status(cfg)
            print(f"Current revision: {cur or 'None'}")
            return 0

        if args.heads:
            _, head = get_migration_status(cfg)
            print(f"Head revision: {head}")
            return 0

        if args.downgrade:
            return run_downgrade(cfg, args.downgrade)

        # Default is upgrade
        return run_upgrade(cfg, revision=args.upgrade, dry_run=args.dry_run)

    except Exception as e:
        logger.exception(f"Migration operation failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
