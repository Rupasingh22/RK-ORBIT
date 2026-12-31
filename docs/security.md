# RK-ORBIT — Security & Safety Model

1. **Read-Only by Default:** `ENABLE_LIVE_AWS=false`, `ENABLE_PRODUCTION_WRITES=false`, and `AI_PROVIDER_MODE=demo`.
2. **Authentication & RBAC:** bcrypt password hashing, signed HS256 JWT access/refresh tokens with hashed refresh tokens stored in PostgreSQL, and 5 operational roles (`admin`, `cloud_engineer`, `finops`, `sre`, `viewer`) enforced server-side on every protected endpoint.
3. **Multi-Tenant Isolation:** Every database query filters by `user.tenant_id`; cross-tenant access is denied and tested.
4. **AI Safety Guardrails:** Strictly read-only, permission-filtered context retrieval, source citations on answers, and prompt-injection pattern blocking. AI recommendations never execute infrastructure changes.
5. **Approval Governance:** Mandatory human review, rollback notes, expiration enforcement, and dry-run sandbox before any supported write operation.
6. **Secrets Hygiene:** No secrets committed; `.env` is gitignored; `k8s/secret.example.yaml` and `terraform.tfvars.example` contain placeholders only; template validator blocks embedded AWS Access Key IDs and credential patterns.
7. **Container Hardening:** Backend container runs as non-root user `orbit`; Nginx adds `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers.
8. **Audit Trail:** All auth, cloud sync, alert, AI query, approval, and dry-run actions are recorded in immutable `audit_logs`.
