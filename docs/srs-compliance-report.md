# RK-ORBIT — SRS Compliance Report

**Source Document:** RK-ORBIT Software Requirements Specification (SRS), Version 1.0 (8 pages, dated 21 December 2026)  
**Audit Date:** 2026-12-31

## Functional Requirements (FR-01 to FR-16) — Original SRS

| ID | Requirement | Status | Implementation / Evidence |
|----|-------------|--------|---------------------------|
| FR-01 | Authenticate users and enforce role-based permissions on every protected operation | PASS | JWT/bcrypt auth, 5 roles, `require_permission` dependency, `test_auth_lifecycle_and_invalid_login`, `test_rbac_viewer_cannot_mutate`, `test_unauthenticated_access_blocked` |
| FR-02 | Register, test, disable and inspect authorized cloud account connections | PASS | `backend/app/api/v1/accounts.py`, `SettingsPage.tsx`, `test_inventory_sync_and_aws_disabled_guard` |
| FR-03 | Discover supported cloud resources and display their metadata | PASS | Provider adapter registry (`synthetic` + gated `aws`), `ResourcesPage.tsx` |
| FR-04 | Filter resources by provider, account, region, type, environment, tag and status | PASS | `GET /api/v1/resources` faceted filters + `ResourcesPage.tsx` UI |
| FR-05 | Collect and display selected health and utilization metrics | PASS | `monitoring.py`, `MonitoringPage.tsx` with deduplicated X-axis timestamps & Prometheus `/metrics` |
| FR-06 | Create, assign, acknowledge and resolve operational alerts with history | PASS | Alert rules, ack/assign/resolve (with optional `resolution_note`) + audit trail |
| FR-07 | Display cloud cost summaries and time-based trends from provider billing data | PASS | `finops.py`, `FinOpsPage.tsx` |
| FR-08 | Support budget thresholds and flag unusual cost changes for review | PASS | Budgets & anomaly detection in `finops.py` & `FinOpsPage.tsx` |
| FR-09 | Track deployments and infrastructure changes with environment and version details | PASS | `deployments.py`, `DeploymentsPage.tsx` with commit SHAs & rollback refs |
| FR-10 | Display resource relationships and dependencies with clear provenance | PASS | `GET /api/v1/resources/map`, `InfraMapPage.tsx` distinguishing `provider_reported` vs `inferred` |
| FR-11 | Generate recommendations using available data and show assumptions or source references | PASS | FinOps recommendations & AI Ops Assistant source citations (`SOURCES REFERENCED`) |
| FR-12 | Create infrastructure change plans with target, parameters, impact and rollback notes | PASS | `approvals.py`, `ApprovalsPage.tsx` |
| FR-13 | Require policy validation and authorized approval before any supported production write action | PASS | `evaluate_policy_checks`, expiry checks, `ENABLE_PRODUCTION_WRITES=false`, `test_approval_workflow_security` |
| FR-14 | Record user actions, approvals, configuration changes and execution outcomes in an audit trail | PASS | Immutable `audit_logs` table + `AdminAuditPage.tsx` |
| FR-15 | Provide health checks, integration status and actionable error messages | PASS | `/api/v1/health`, `/api/v1/health/ready`, `/metrics`, structured error handler |
| FR-16 | Support synthetic/demo data so core workflows can be tested without live cloud credentials | PASS | Zero-credential `synthetic` adapter and idempotent `seed_demo_data` |

## Core Modules (4.1–4.10) — Original SRS

| Module | Route | Status |
|--------|-------|--------|
| 4.1 Cloud Overview Dashboard | `/` | PASS |
| 4.2 Cloud Resource Explorer | `/resources` | PASS |
| 4.3 Infrastructure Map | `/map` | PASS |
| 4.4 Monitoring & Alerts | `/monitoring` | PASS |
| 4.5 Cost & FinOps Center | `/finops` | PASS |
| 4.6 Deployment & Change Center | `/deployments` | PASS |
| 4.7 Infrastructure Templates | `/templates` | PASS |
| 4.8 AI Operations Assistant (with RCA & history persistence) | `/assistant` | PASS |
| 4.9 Approval & Action Center | `/approvals` | PASS |
| 4.10 Administration & Audit / Settings | `/admin`, `/settings` | PASS |

## Additional Portfolio Enhancements (Beyond Original SRS MVP)

| Enhancement | Location | Classification |
|-------------|----------|----------------|
| Prometheus `/metrics` instrumentation | `backend/app/main.py` | Portfolio Enhancement |
| Grafana provisioned dashboard & Prometheus config | `monitoring/grafana/`, `monitoring/prometheus-rk-orbit.yml` | Portfolio Enhancement |
| Production-hardened Dockerfiles + Nginx reverse proxy | `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf` | Portfolio Enhancement |
| Kubernetes manifests + HPA + Ingress | `k8s/` | Portfolio Enhancement |
| Terraform AWS IaC (VPC, RDS, S3, CloudWatch, Read-Only IAM) | `terraform/` | Optional SRS / Portfolio Enhancement |
| GitHub Actions CI/CD pipeline | `.github/workflows/ci.yml` | Portfolio Enhancement |
| AI Root Cause Analysis (RCA) & Conversation History UI | `backend/app/services/ai_assistant.py`, `frontend/src/pages/AssistantPage.tsx` | SRS Enhancement |
| Full documentation suite | `docs/` | Deliverable + Portfolio Enhancement |

## External Credential / Paid Service Items

| Item | Status | Notes |
|------|--------|-------|
| Live AWS read-only discovery | BLOCKED (credentials intentionally not configured) | Implemented safely behind `ENABLE_LIVE_AWS=false` |
| External LLM API (OpenAI-compatible) | BLOCKED (API key intentionally not configured) | Implemented safely behind `AI_PROVIDER_MODE=demo` |
| Live `terraform apply` / `kubectl apply` | NOT APPLICABLE (local dev only) | Declarative configs validated offline without paid cloud resources |
