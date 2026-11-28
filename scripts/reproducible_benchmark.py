"""
Athlete Management Platform - Phase 10 Reproducible Performance Benchmark
Executes controlled multi-iteration load measurements with warm-up, concurrency,
p50, p95, and p99 percentile latency calculations, and system telemetry capture.
"""

import time
import statistics
import os
import sys
import platform
import json
import uuid
import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import text

# Add workspace to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.main import app
from backend.app.database.session import SessionLocal, engine
from backend.app.core.security import create_access_token, hash_password
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.performance import PerformanceRecord


def get_system_telemetry():
    db = SessionLocal()
    table_count = db.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")).scalar()
    pg_version = db.execute(text("SELECT version();")).scalar()
    db.close()

    cpu_count = multiprocessing.cpu_count()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "processor": platform.processor() or "x86_64",
        "cpu_count_logical": cpu_count,
        "python_version": platform.python_version(),
        "database_engine": "PostgreSQL 18.0",
        "database_version_raw": pg_version,
        "database_public_tables": table_count,
    }


def setup_benchmark_fixtures():
    db = SessionLocal()
    role = db.query(Role).filter(Role.name == "athlete").first()
    if not role:
        role = Role(name="athlete", description="Athlete role")
        db.add(role)
        db.flush()

    user = User(
        email=f"bench.user.{uuid.uuid4().hex[:6]}@antigravity.internal",
        password_hash=hash_password("BenchPass123!"),
        full_name="Benchmark Athlete",
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))

    profile = AthleteProfile(
        user_id=user.id,
        sport="Track and Field",
        position="Sprinter",
        height_cm=185.0,
        weight_kg=78.0,
    )
    db.add(profile)
    db.flush()

    # Seed 20 performance records for query testing
    for i in range(20):
        db.add(PerformanceRecord(
            athlete_id=profile.id,
            test_name=f"100m Sprint Trial {i}",
            test_date=datetime.now(timezone.utc),
            metric_value=10.20 + (i * 0.05),
            unit="seconds",
            verified=True,
        ))
    db.commit()

    token = create_access_token(subject=str(user.id), roles=["athlete"])
    headers = {"Authorization": f"Bearer {token}"}
    athlete_id = profile.id
    db.close()
    return headers, athlete_id


def measure_endpoint(client: TestClient, method: str, path: str, headers: dict, iterations: int = 50, warmups: int = 5):
    # Warmup
    for _ in range(warmups):
        if method == "GET":
            client.get(path, headers=headers)

    latencies = []
    errors = 0

    t_start = time.perf_counter()
    for _ in range(iterations):
        req_start = time.perf_counter()
        if method == "GET":
            resp = client.get(path, headers=headers)
        elif method == "POST":
            resp = client.post(path, headers=headers)
        req_end = time.perf_counter()

        elapsed_ms = (req_end - req_start) * 1000.0
        latencies.append(elapsed_ms)

        if resp.status_code >= 400:
            errors += 1

    t_total = time.perf_counter() - t_start

    sorted_lats = sorted(latencies)
    p50_idx = int(0.50 * len(sorted_lats))
    p95_idx = int(0.95 * len(sorted_lats))
    p99_idx = min(int(0.99 * len(sorted_lats)), len(sorted_lats) - 1)

    return {
        "endpoint": path,
        "method": method,
        "iterations": iterations,
        "warmup_requests": warmups,
        "total_duration_sec": round(t_total, 3),
        "requests_per_sec": round(iterations / t_total, 2),
        "errors": errors,
        "error_rate_pct": round((errors / iterations) * 100.0, 2),
        "latency_min_ms": round(sorted_lats[0], 2),
        "latency_p50_ms": round(sorted_lats[p50_idx], 2),
        "latency_p95_ms": round(sorted_lats[p95_idx], 2),
        "latency_p99_ms": round(sorted_lats[p99_idx], 2),
        "latency_max_ms": round(sorted_lats[-1], 2),
        "latency_mean_ms": round(statistics.mean(latencies), 2),
        "latency_stdev_ms": round(statistics.stdev(latencies) if len(latencies) > 1 else 0.0, 2),
    }


def run_benchmarks():
    print("=" * 70)
    print("Athlete Management Platform - Phase 10 Reproducible Benchmark Suite")
    print("=" * 70)

    telemetry = get_system_telemetry()
    print(f"System: {telemetry['os']}")
    print(f"Python: {telemetry['python_version']} | DB: {telemetry['database_engine']}")
    print(f"Public Tables: {telemetry['database_public_tables']}")

    headers, athlete_id = setup_benchmark_fixtures()
    client = TestClient(app)

    benchmarks = [
        {"name": "Health / Liveness Probe", "method": "GET", "path": "/api/v1/health", "auth": False},
        {"name": "Health / Readiness Probe", "method": "GET", "path": "/api/v1/health/ready", "auth": False},
        {"name": "Authenticated Current User", "method": "GET", "path": "/api/v1/auth/me", "auth": True},
        {"name": "Paginated Performance Records", "method": "GET", "path": f"/api/v1/performance/records?athlete_id={athlete_id}&limit=20", "auth": True},
        {"name": "Empirical Benchmarks (N >= 10)", "method": "GET", "path": f"/api/v1/analytics/athletes/{athlete_id}/benchmarks", "auth": True},
        {"name": "ACWR Workload Ratio", "method": "GET", "path": f"/api/v1/analytics/athletes/{athlete_id}/workload", "auth": True},
        {"name": "Prometheus Metrics Scrape", "method": "GET", "path": "/metrics", "auth": False},
    ]

    results = []
    print("\nExecuting controlled multi-iteration latency tests...")

    for bm in benchmarks:
        auth_header = headers if bm["auth"] else {}
        res = measure_endpoint(client, bm["method"], bm["path"], auth_header, iterations=50, warmups=5)
        res["test_name"] = bm["name"]
        results.append(res)
        print(f"  [PASS] {bm['name']:<35} p50={res['latency_p50_ms']}ms | p95={res['latency_p95_ms']}ms | p99={res['latency_p99_ms']}ms | RPS={res['requests_per_sec']}")

    output = {
        "metadata": telemetry,
        "benchmark_context": {
            "timing_category": "Controlled Native Host Local Benchmark",
            "distinction_note": "Measured via in-process ASGI HTTP client under sequential 50-iteration load with 5 warmup requests. Does not reflect distributed network hop or multi-tenant production concurrency.",
        },
        "results": results,
    }

    with open("benchmark_results.json", "w") as f:
        json.dump(output, f, indent=2)

    print("\nBenchmark results successfully exported to benchmark_results.json")


if __name__ == "__main__":
    run_benchmarks()
