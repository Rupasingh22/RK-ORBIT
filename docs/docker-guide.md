# RK-ORBIT — Docker Setup Guide

## Stack Services (`docker-compose.yml`)

| Service | Port | Profile | Persistent Volume | Healthcheck |
|---------|------|---------|-------------------|-------------|
| `postgres` (PostgreSQL 16) | `127.0.0.1:5433` | default | `rk-orbit-pg-data` | `pg_isready` |
| `backend` (FastAPI) | `127.0.0.1:8000` | default | — | `/api/v1/health` |
| `frontend` (Nginx + React) | `127.0.0.1:5173` | default | — | `/healthz` |
| `redis` (Redis 7) | `127.0.0.1:6379` | `cache` | `rk-orbit-redis-data` | `redis-cli ping` |
| `prometheus` (v2.55.1) | `127.0.0.1:9090` | `monitoring` | `rk-orbit-prometheus-data` | — |
| `grafana` (11.4.0) | `127.0.0.1:3000` | `monitoring` | `rk-orbit-grafana-data` | — |

## Commands

```powershell
# Core stack (PostgreSQL + Backend + Frontend)
docker compose -f docker-compose.yml up --build -d

# Include Prometheus + Grafana monitoring stack
docker compose -f docker-compose.yml --profile monitoring up --build -d

# Include optional Redis cache
docker compose -f docker-compose.yml --profile cache --profile monitoring up --build -d

# Run Alembic migrations inside the backend container
docker compose -f docker-compose.yml exec backend alembic upgrade head

# Stop stack (preserving volumes)
docker compose -f docker-compose.yml down
```

> Supply `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, and `GRAFANA_ADMIN_PASSWORD` via a local `.env` file (never committed).
