#!/usr/bin/env python3
"""
Athlete Management Platform - Database Migration Entrypoint
Convenient top-level wrapper invoking backend/app/cli/migrate.py
"""

import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.cli.migrate import main

if __name__ == "__main__":
    sys.exit(main())
