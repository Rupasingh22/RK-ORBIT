# RK-ORBIT — API Documentation

Live interactive OpenAPI docs are served by FastAPI:
- Swagger UI: `http://127.0.0.1:8000/api/docs`
- ReDoc: `http://127.0.0.1:8000/api/redoc`
- OpenAPI JSON: `http://127.0.0.1:8000/api/openapi.json`
- Prometheus metrics: `http://127.0.0.1:8000/metrics`

## Endpoint Groups (`/api/v1`)

| Prefix | Purpose | Auth |
|--------|---------|------|
| `/health`, `/health/ready` | Liveness and PostgreSQL/worker readiness checks | Public |
| `/auth/*` | Register, login, refresh, logout, current user (`/me`) | Public / Bearer JWT |
| `/accounts` | Register, test, sync, disable, and inspect cloud accounts | `accounts:*` |
| `/resources`, `/resources/overview`, `/resources/map` | Paginated/filtered inventory, KPIs, topology graph | `resources:read` |
| `/monitoring/*` | Time-series metrics, worker status, alert rules, alerts (ack/resolve/assign) | `monitoring:read`, `alerts:manage` |
| `/finops/*` | Cost summary, trends, budgets, anomalies, idle resources, recommendations | `finops:read` |
| `/deployments` | Deployment history, commit SHAs, rollback references | `deployments:read` |
| `/templates`, `/templates/validate` | Reusable blueprint catalog and secret/structure validation | `templates:read` |
| `/ai/ask`, `/ai/conversations`, `/ai/conversations/{id}` | Read-only source-grounded Q&A, RCA, and conversation history | `ai:read` |
| `/approvals/plans/*` | Propose, policy-check, approve, reject, and dry-run execute plans | `changes:*` |
| `/admin/*` | Users, roles, settings, and immutable audit trail | `admin:*` |

> **Note:** Pydantic `EmailStr` rejects `.local` special-use domains on `/api/v1/auth/register`. Register accounts with a standard domain (e.g., `operator@company.com`).
