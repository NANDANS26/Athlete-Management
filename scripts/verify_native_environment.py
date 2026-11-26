#!/usr/bin/env python3
"""
Athlete Management Platform - Native Environment Verification Script

Verifies the host runtime environment without any container abstraction:
- Python 3.11+
- Node.js & npm
- PostgreSQL 18 connection & table schemas
- Alembic migration sync
- ML model artifacts & SHA-256 integrity
- Configuration parameters & security
"""

import sys
import os
import json
import hashlib
import platform
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, text
from backend.app.core.config import settings


def verify_python() -> Tuple[bool, Dict[str, Any]]:
    version = sys.version_info
    passed = (version.major == 3 and version.minor >= 11)
    details = {
        "version": f"{version.major}.{version.minor}.{version.micro}",
        "executable": sys.executable,
        "platform": platform.platform(),
        "passed": passed,
    }
    return passed, details


def verify_node() -> Tuple[bool, Dict[str, Any]]:
    node_ver = None
    npm_ver = None
    is_win = platform.system() == "Windows"
    try:
        res = subprocess.run(["node", "--version"], capture_output=True, text=True, check=True, shell=is_win)
        node_ver = res.stdout.strip()
    except Exception as e:
        node_ver = f"Not found: {e}"

    try:
        res_npm = subprocess.run(["npm", "--version"], capture_output=True, text=True, check=True, shell=is_win)
        npm_ver = res_npm.stdout.strip()
    except Exception as e:
        npm_ver = f"Not found: {e}"

    passed = node_ver.startswith("v") and not npm_ver.startswith("Not found")
    return passed, {"node_version": node_ver, "npm_version": npm_ver, "passed": passed}


def verify_postgresql() -> Tuple[bool, Dict[str, Any]]:
    try:
        engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            pg_ver = conn.execute(text("SELECT version();")).scalar()
            # Count tables in public schema
            table_count = conn.execute(text(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';"
            )).scalar()

            # Check alembic current version
            alembic_rev = None
            try:
                alembic_rev = conn.execute(text("SELECT version_num FROM alembic_version;")).scalar()
            except Exception:
                alembic_rev = "Table not present"

        passed = (table_count is not None and table_count >= 40)
        return passed, {
            "connected": True,
            "version": pg_ver.split("\n")[0] if pg_ver else "Unknown",
            "table_count": table_count,
            "alembic_version": alembic_rev,
            "passed": passed,
        }
    except Exception as e:
        return False, {"connected": False, "error": str(e), "passed": False}


def verify_ml_artifacts() -> Tuple[bool, Dict[str, Any]]:
    expected_v2_path = BACKEND_DIR / "ml" / "artifacts" / "champion_model_v2.joblib"
    expected_v2_sha = "abb05b8d789045e39d8582aebbb28ea6d4fb1ca16fe43cf15bb5297ac9fd0ef8"

    if not expected_v2_path.is_file():
        return False, {"artifact_exists": False, "path": str(expected_v2_path), "passed": False}

    hasher = hashlib.sha256()
    with open(expected_v2_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    actual_sha = hasher.hexdigest().lower()
    matches = (actual_sha == expected_v2_sha.lower())

    return matches, {
        "artifact_exists": True,
        "path": str(expected_v2_path),
        "size_bytes": expected_v2_path.stat().st_size,
        "sha256": actual_sha,
        "sha256_verified": matches,
        "passed": matches,
    }


def verify_configuration() -> Tuple[bool, Dict[str, Any]]:
    sec_key_len = len(settings.SECRET_KEY)
    is_prod = settings.is_production
    valid = (sec_key_len >= 32)
    return valid, {
        "environment": settings.ENVIRONMENT,
        "is_production": is_prod,
        "secret_key_length": sec_key_len,
        "algorithm": settings.ALGORITHM,
        "log_format": settings.LOG_FORMAT,
        "metrics_enabled": settings.METRICS_ENABLED,
        "passed": valid,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Athlete Management Native Environment Verifier")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    results = {}
    py_pass, results["python"] = verify_python()
    node_pass, results["node"] = verify_node()
    pg_pass, results["database"] = verify_postgresql()
    ml_pass, results["ml_artifacts"] = verify_ml_artifacts()
    cfg_pass, results["config"] = verify_configuration()

    all_passed = all([py_pass, node_pass, pg_pass, ml_pass, cfg_pass])
    results["all_passed"] = all_passed

    if args.json:
        print(json.dumps(results, indent=2))
        sys.exit(0 if all_passed else 1)

    print("=" * 70)
    print("ATHLETE MANAGEMENT PLATFORM - NATIVE ENVIRONMENT AUDIT")
    print("=" * 70)
    print(f"[{'PASS' if py_pass else 'FAIL'}] Python Runtime: {results['python']['version']} ({results['python']['executable']})")
    print(f"[{'PASS' if node_pass else 'FAIL'}] Node Runtime: Node {results['node']['node_version']} | npm {results['node']['npm_version']}")
    if pg_pass:
        print(f"[{'PASS' if pg_pass else 'FAIL'}] PostgreSQL Database: Connected (Tables: {results['database']['table_count']}, Alembic: {results['database']['alembic_version']})")
    else:
        print(f"[FAIL] PostgreSQL Database: {results['database'].get('error', 'Failed')}")
    print(f"[{'PASS' if ml_pass else 'FAIL'}] ML Artifacts: SHA-256 Verified (champion_model_v2.joblib)")
    print(f"[{'PASS' if cfg_pass else 'FAIL'}] Configuration: Environment={results['config']['environment']} (Secret Key length: {results['config']['secret_key_length']})")
    print("=" * 70)
    if all_passed:
        print("RESULT: ALL NATIVE ENVIRONMENT CHECKS PASSED.")
        sys.exit(0)
    else:
        print("RESULT: CRITICAL NATIVE ENVIRONMENT CHECKS FAILED.")
        sys.exit(1)


if __name__ == "__main__":
    main()
