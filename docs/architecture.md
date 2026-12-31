# RK-ORBIT — Architecture Overview

RK-ORBIT is a modular, multi-tenant, approval-gated **Intelligent Cloud Infrastructure Platform** built on a clean layered architecture aligned with SRS Section 8.

## Layers

1. **Presentation Layer (`frontend/`)** — React 19, TypeScript, Vite, Tailwind CSS v3, React Router, Recharts, Lucide React. Provides 11 operational modules plus Auth with strict dark glassmorphic command-center UI.
2. **API Layer (`backend/app/api/v1/`)** — FastAPI with typed Pydantic v2 schemas, JWT/bcrypt authentication, server-side RBAC, structured JSON logging, request-ID middleware, and Prometheus `/metrics`.
3. **Domain Services (`backend/app/services/`)** — Inventory sync, monitoring & alert workflows, FinOps analytics, template structure & secret validation, source-grounded AI Operations Assistant (with RCA & prompt-injection guardrails), policy-checked approvals & dry-run sandbox, and immutable audit logging.
4. **Provider Adapter Layer (`backend/app/services/providers/`)** — Registry pattern supporting a zero-credential `synthetic` adapter and a gated read-only `aws` (boto3) adapter (`ENABLE_LIVE_AWS=false` by default).
5. **Data Layer (`backend/app/db/`)** — PostgreSQL 16 (async SQLAlchemy 2.x + AsyncPG) with Alembic migrations (`76b53bfe9c6c`, 22 tables). Strict server-side `tenant_id` scoping on every protected query.
6. **Observability & Operations Layer (`monitoring/`, `k8s/`, `terraform/`, `.github/`)** — Prometheus scraping, Grafana dashboard provisioning, production Dockerfiles, Docker Compose stack, Kubernetes manifests + HPA, Terraform AWS IaC, and GitHub Actions CI/CD.

## Data Flow

```text
Authorized Cloud Account -> Provider Adapter (read-only) -> Normalization Services
  -> PostgreSQL 16 (tenant-isolated) -> FastAPI REST API (/api/v1/*) -> React Dashboard
                                      -> Prometheus (/metrics) -> Grafana
                                      -> AI Assistant (read-only, permission-filtered, cited)
Proposed Change Plan -> Policy Checks -> Human Approval -> Dry-Run Sandbox -> Audit Trail
```
