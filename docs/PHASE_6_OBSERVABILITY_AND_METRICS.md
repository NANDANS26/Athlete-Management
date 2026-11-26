# PHASE 6 OBSERVABILITY AND METRICS
## Comprehensive Telemetry, Request Tracing & Prometheus Catalog
### Athlete Management Platform

This document catalogs the observability architecture, structured JSON logging schemas, request correlation mechanisms, and Prometheus metrics exposed by the Athlete Management Platform.

---

## 1. Structured Logging & Correlation Architecture

### 1.1. Request Correlation ID Lifecycle
1. Incoming HTTP requests are intercepted by `CorrelationIdMiddleware` (`backend/app/core/middleware.py`).
2. If the request contains an `X-Correlation-ID` header matching `^[a-zA-Z0-9_\-]{1,64}$`, it is accepted. Otherwise, a standard UUID4 hex string is generated.
3. The identifier is stored in `backend.app.core.logging.correlation_id_ctx` (Python `ContextVar`), ensuring thread and async task isolation without race conditions.
4. Response headers attach:
   - `X-Correlation-ID`: Current trace identifier.
   - `X-Process-Time`: Nanosecond-accurate execution duration in seconds.

### 1.2. Structured JSON Log Schema
When `LOG_FORMAT=json`, log messages are output as newline-delimited JSON:
```json
{
  "timestamp": "2026-11-26T19:00:58.123456+00:00",
  "level": "INFO",
  "logger": "athlete_management.http",
  "event": "HTTP GET /api/v1/health/live -> 200 (1.24ms)",
  "environment": "production",
  "correlation_id": "da324d474d7d4271a9b3fe3532eee7ce",
  "http": {
    "method": "GET",
    "path": "/api/v1/health/live",
    "status_code": 200,
    "duration_ms": 1.24,
    "client_ip": "127.0.0.1"
  }
}
```

### 1.3. Credential Redaction Rules
All logs pass through automatic redaction before emission:
- **Keys Redacted:** Any key matching `(password|secret|token|jwt|auth|access_token|refresh_token|cookie|api_key|credential|ssn|private)`.
- **URL Query Parameters:** Sensitive query keys (`token=...`, `password=...`, `key=...`) are replaced with `[REDACTED]`.

---

## 2. Prometheus Metrics Catalog

All metrics are exposed at the native `/metrics` endpoint using `prometheus_client`.

### 2.1. HTTP Metrics (Bounded Low-Cardinality)
| Metric Name | Type | Labels | Description |
|---|---|---|---|
| `http_requests_total` | Counter | `method`, `handler`, `status` | Total processed HTTP requests |
| `http_request_duration_seconds` | Histogram | `method`, `handler` | Latency in seconds (Buckets: 5ms to 10s) |
| `http_requests_in_progress` | Gauge | `method`, `handler` | Currently active in-flight requests |
| `http_errors_total` | Counter | `method`, `handler`, `status`, `error_type` | Total HTTP error responses |

*Note on Cardinality:* The `handler` label is populated using route templates (`/api/v1/ai/insights/{athlete_id}`) rather than raw URLs to prevent cardinality explosion from athlete or user UUIDs.

### 2.2. Machine Learning Telemetry
| Metric Name | Type | Labels | Description |
|---|---|---|---|
| `ml_inference_requests_total` | Counter | `model_name`, `model_version`, `prediction_strategy`, `status` | Total ML inferences executed |
| `ml_inference_duration_seconds` | Histogram | `model_name`, `model_version`, `prediction_strategy` | Inference execution latency |
| `ml_inference_errors_total` | Counter | `model_name`, `model_version`, `error_type` | Total inference failures |

*Labels:*
- `prediction_strategy`: `cold_start`, `repeat_trial_persistence`, `hybrid_calibrated`
- `status`: `success`, `error`

### 2.3. Database Connection Pool Metrics
| Metric Name | Type | Labels | Description |
|---|---|---|---|
| `db_pool_size` | Gauge | *None* | Configured maximum pool connections |
| `db_pool_checked_out_connections` | Gauge | *None* | Connections currently in active use |
| `db_pool_checked_in_connections` | Gauge | *None* | Idle connections waiting in the pool |
| `db_pool_overflow_connections` | Gauge | *None* | Connections created beyond base pool size |
| `db_pool_checkout_failures_total` | Counter | *None* | Connection checkout timeouts or errors |

---

## 3. Metrics Access Control & Scraping

### Access Protection
Access to `/metrics` is governed by `backend.app.core.metrics.verify_metrics_access`:
1. **Feature Enablement:** If `METRICS_ENABLED=False`, `/metrics` returns `404 Not Found`.
2. **IP Whitelisting:** If `METRICS_ALLOWED_IPS` is defined, requests from non-whitelisted IPs return `403 Forbidden`.
3. **Authentication:** If `METRICS_HTTP_AUTH_TOKEN` is defined, scrapers must provide either:
   - `Authorization: Bearer <TOKEN>`
   - `X-Metrics-Token: <TOKEN>`
   Failure returns `401 Unauthorized`.

### Prometheus Scrape Configuration (`prometheus.yml`)
```yaml
scrape_configs:
  - job_name: 'athlete_management_backend'
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: '/metrics'
    bearer_token: 'YOUR_METRICS_HTTP_AUTH_TOKEN'
    static_configs:
      - targets: ['127.0.0.1:8000']
        labels:
          environment: 'production'
          app: 'athlete-management'
```

---

## 4. Sample PromQL Queries for Monitoring

- **Request Rate (req/sec):**
  ```promql
  sum(rate(http_requests_total[1m])) by (handler, status)
  ```
- **P95 Latency by Endpoint:**
  ```promql
  histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, handler))
  ```
- **Error Rate Percentage:**
  ```promql
  sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) * 100
  ```
- **Database Pool Utilization:**
  ```promql
  db_pool_checked_out_connections / db_pool_size * 100
  ```
- **ML Inference P99 Latency:**
  ```promql
  histogram_quantile(0.99, sum(rate(ml_inference_duration_seconds_bucket[5m])) by (le, prediction_strategy))
  ```
