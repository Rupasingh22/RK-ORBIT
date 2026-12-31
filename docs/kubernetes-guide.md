# RK-ORBIT — Kubernetes Deployment Guide

> **Classification:** Additional Portfolio Enhancement (beyond core SRS MVP).

Manifests live in `k8s/` and use Kustomize (`k8s/kustomization.yaml`).

## Included Resources
- `namespace.yaml` — `rk-orbit` namespace
- `configmap.yaml` — Non-secret runtime defaults (`ENABLE_LIVE_AWS=false`, `ENABLE_PRODUCTION_WRITES=false`)
- `secret.example.yaml` — Template only (never commit real secrets)
- `postgres.yaml` — StatefulSet + headless Service + `10Gi` PVC + probes
- `backend.yaml` — 2-replica non-root Deployment, Service, Prometheus scrape annotations, readiness/liveness probes, and HPA (`2–6` replicas at 70% CPU)
- `frontend.yaml` — 2-replica Nginx Deployment + Service with `/healthz` probes
- `ingress.yaml` — Nginx Ingress routing `/api` → `backend:8000` and `/` → `frontend:80`

## Validation & Deployment

```powershell
# Validate rendered manifests without touching a cluster
kubectl kustomize k8s

# Create real Secret (never commit)
kubectl create secret generic rk-orbit-secrets -n rk-orbit `
  --from-literal=POSTGRES_PASSWORD='<STRONG_PASSWORD>' `
  --from-literal=DATABASE_URL='postgresql+asyncpg://rk_orbit_app:<STRONG_PASSWORD>@postgres:5432/rk_orbit_dev' `
  --from-literal=JWT_SECRET_KEY='<OPENSSL_RAND_HEX_32>'

# Apply manifests
kubectl apply -k k8s

# Rollback a deployment
kubectl rollout undo deployment/rk-orbit-backend -n rk-orbit
```
