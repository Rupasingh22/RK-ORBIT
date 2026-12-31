# RK-ORBIT — Intelligent Cloud Infrastructure Platform

Enterprise-grade, multi-tenant cloud operations platform featuring read-only inventory discovery, monitoring & alerts, FinOps cost intelligence, dependency mapping, reusable template validation, a source-grounded AI Operations Assistant (with root cause analysis & persisted history), an approval-gated dry-run change center, Prometheus/Grafana observability, Kubernetes manifests, Terraform AWS IaC, and GitHub Actions CI/CD.

> **Safety Defaults:** Live AWS connections are disabled (`ENABLE_LIVE_AWS=false`), production writes are disabled (`ENABLE_PRODUCTION_WRITES=false`), and the AI Operations Assistant is strictly read-only (`AI_PROVIDER_MODE=demo`). Synthetic demo data is explicitly labelled `data_source: "synthetic"`.

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v3, React Router, Lucide React, Recharts, Nginx (Docker)
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x (async), AsyncPG, Alembic, PyJWT, bcrypt, boto3, prometheus-client
- **Database:** PostgreSQL 16 (`rk_orbit_dev` / `rk_orbit_test`, 22 tables, Alembic head `76b53bfe9c6c`)
- **DevOps & Observability:** Docker & Docker Compose, Prometheus, Grafana, Kubernetes (Kustomize + HPA), Terraform (AWS), GitHub Actions CI/CD

## Quick Start (Local Development — PowerShell)

```powershell
# 1. Start the backend
Set-Location D:\new-project\RK-ORBIT\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000

# 2. Start the frontend
Set-Location D:\new-project\RK-ORBIT\frontend
npm run dev
```

Open `http://localhost:5173` and create an account using a standard email domain (e.g., `operator@company.com` — Pydantic `EmailStr` rejects `.local`).

## Docker Compose (Full Stack + Monitoring)

```powershell
Set-Location D:\new-project\RK-ORBIT
docker compose -f docker-compose.yml --profile monitoring up --build -d
```

- App: `http://127.0.0.1:5173`
- API Docs: `http://127.0.0.1:8000/api/docs`
- Backend Metrics: `http://127.0.0.1:8000/metrics`
- Prometheus: `http://127.0.0.1:9090`
- Grafana: `http://127.0.0.1:3000`

## Testing & Validation

```powershell
# Backend tests (PostgreSQL)
Set-Location D:\new-project\RK-ORBIT\backend
.\.venv\Scripts\pytest.exe -v

# Frontend checks
Set-Location D:\new-project\RK-ORBIT\frontend
npx tsc --noEmit
npm run lint
npm run build

# Infrastructure validation
kubectl kustomize k8s
Set-Location D:\new-project\RK-ORBIT\terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

## Documentation

- [Architecture Overview](docs/architecture.md)
- [API Documentation](docs/api.md)
- [SRS Compliance Report](docs/srs-compliance-report.md)
- [Docker Setup Guide](docs/docker-guide.md)
- [Kubernetes Guide](docs/kubernetes-guide.md)
- [Terraform Guide](docs/terraform-guide.md)
- [Monitoring & Observability Guide](docs/monitoring-guide.md)
- [CI/CD Guide](docs/cicd-guide.md)
- [Security Model](docs/security.md)
- [Testing Guide](docs/testing.md)
- [Project Progress Tracker](PROJECT_PROGRESS.md)
