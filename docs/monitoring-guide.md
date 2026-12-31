# RK-ORBIT — Monitoring & Observability Guide

## Prometheus Metrics (`/metrics`)
The FastAPI backend exposes standard Prometheus metrics via `prometheus-client`:
- `rk_orbit_http_requests_total{method, path, status_code}` — Counter of handled requests
- `rk_orbit_http_request_duration_seconds{method, path}` — Histogram of API latencies (p50/p95/p99)

## Prometheus & Grafana Stack
- Scrape config: `monitoring/prometheus-rk-orbit.yml` (scrapes `backend:8000/metrics` every 15s)
- Grafana datasource provisioning: `monitoring/grafana/provisioning/datasources/prometheus.yml`
- Grafana dashboard provisioning: `monitoring/grafana/provisioning/dashboards/dashboards.yml`
- Prebuilt dashboard: `monitoring/grafana/dashboards/rk-orbit-overview.json` (Request rate, total requests, 5xx error %, p95 latency, requests by route, latency quantiles)

> Note: Existing `compose.yaml` and `monitoring/prometheus.yml` from the repo baseline are preserved untouched.

## Launch Monitoring Stack

```powershell
docker compose -f docker-compose.yml --profile monitoring up -d
```
- Prometheus UI: `http://127.0.0.1:9090`
- Grafana UI: `http://127.0.0.1:3000`
