#!/usr/bin/env python3
"""
Athlete Management Platform - Native Host Health & Readiness Prober

Probes native HTTP service health:
- Liveness (/api/v1/health/live)
- Readiness (/api/v1/health/ready)
- Optional Prometheus metrics endpoint (/metrics)
"""

import sys
import json
import time
import argparse
import urllib.request
import urllib.error
from typing import Dict, Any, Tuple


def probe_endpoint(
    url: str,
    timeout: float = 5.0,
    headers: Dict[str, str] = None,
) -> Tuple[bool, int, float, Any]:
    """Execute HTTP GET request and record response code, latency and body."""
    headers = headers or {}
    req = urllib.request.Request(url, headers=headers)
    start_time = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            status_code = response.getcode()
            content = response.read().decode("utf-8")
            try:
                data = json.loads(content)
            except Exception:
                data = content[:200]
            return (200 <= status_code < 400), status_code, latency_ms, data
    except urllib.error.HTTPError as e:
        latency_ms = (time.perf_counter() - start_time) * 1000.0
        error_body = e.read().decode("utf-8")
        try:
            data = json.loads(error_body)
        except Exception:
            data = error_body[:200]
        return False, e.code, latency_ms, data
    except Exception as e:
        latency_ms = (time.perf_counter() - start_time) * 1000.0
        return False, 0, latency_ms, str(e)


def main():
    parser = argparse.ArgumentParser(description="Athlete Management Service Health Prober")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Service base URL")
    parser.add_argument("--timeout", type=float, default=5.0, help="Probe timeout in seconds")
    parser.add_argument("--check-metrics", action="store_true", help="Also probe /metrics endpoint")
    parser.add_argument("--metrics-token", default=None, help="Auth token for /metrics if required")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    live_url = f"{base_url}/api/v1/health/live"
    ready_url = f"{base_url}/api/v1/health/ready"
    metrics_url = f"{base_url}/metrics"

    results: Dict[str, Any] = {}

    # Probe liveness
    live_ok, live_code, live_lat, live_body = probe_endpoint(live_url, args.timeout)
    results["liveness"] = {
        "url": live_url,
        "healthy": live_ok and isinstance(live_body, dict) and live_body.get("status") == "online",
        "status_code": live_code,
        "latency_ms": round(live_lat, 2),
        "response": live_body,
    }

    # Probe readiness
    ready_ok, ready_code, ready_lat, ready_body = probe_endpoint(ready_url, args.timeout)
    results["readiness"] = {
        "url": ready_url,
        "healthy": ready_ok and isinstance(ready_body, dict) and ready_body.get("ready") is True,
        "status_code": ready_code,
        "latency_ms": round(ready_lat, 2),
        "response": ready_body,
    }

    # Optional metrics probe
    if args.check_metrics:
        headers = {}
        if args.metrics_token:
            headers["Authorization"] = f"Bearer {args.metrics_token}"
        met_ok, met_code, met_lat, met_body = probe_endpoint(metrics_url, args.timeout, headers=headers)
        results["metrics"] = {
            "url": metrics_url,
            "healthy": met_ok,
            "status_code": met_code,
            "latency_ms": round(met_lat, 2),
        }

    overall_healthy = results["liveness"]["healthy"] and results["readiness"]["healthy"]
    if args.check_metrics and not results["metrics"]["healthy"]:
        overall_healthy = False

    results["overall_healthy"] = overall_healthy

    if args.json:
        print(json.dumps(results, indent=2))
        sys.exit(0 if overall_healthy else 1)

    print("=" * 65)
    print("ATHLETE MANAGEMENT PLATFORM - NATIVE HEALTH STATUS")
    print("=" * 65)
    print(f"Liveness  : [{'OK' if results['liveness']['healthy'] else 'FAIL'}] HTTP {results['liveness']['status_code']} ({results['liveness']['latency_ms']} ms)")
    print(f"Readiness : [{'OK' if results['readiness']['healthy'] else 'FAIL'}] HTTP {results['readiness']['status_code']} ({results['readiness']['latency_ms']} ms)")
    if args.check_metrics:
        print(f"Metrics   : [{'OK' if results['metrics']['healthy'] else 'FAIL'}] HTTP {results['metrics']['status_code']} ({results['metrics']['latency_ms']} ms)")
    print("=" * 65)

    if overall_healthy:
        print("OVERALL HEALTH: OPERATIONAL")
        sys.exit(0)
    else:
        print("OVERALL HEALTH: UNHEALTHY / DEGRADED")
        sys.exit(1)


if __name__ == "__main__":
    main()
