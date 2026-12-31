# RK-ORBIT — CI/CD Documentation

> **Classification:** Additional Portfolio Enhancement.

GitHub Actions workflow: `.github/workflows/ci.yml`

## Jobs
1. **`backend-test`**: Starts a PostgreSQL 16 service container, installs Python 3.13 dependencies, runs `python -m compileall -q app`, and executes `pytest -v` against `rk_orbit_test`.
2. **`frontend-build`**: Installs Node 22 dependencies with `npm ci`, runs `npx tsc --noEmit`, `npm run lint`, and `npm run build`.
3. **`docker-build`**: Builds both `backend` and `frontend` Docker images after tests and builds pass.
4. **`infra-validate`**: Runs `terraform fmt -check -recursive`, `terraform init -backend=false`, `terraform validate`, and `kubectl kustomize k8s`.

## Deployment & Rollback Policy
- Production writes remain disabled by default (`ENABLE_PRODUCTION_WRITES=false`).
- Automated CI validates code, images, and IaC; production deploys require explicit human approval.
- Rollback via `kubectl rollout undo deployment/rk-orbit-backend -n rk-orbit` or PostgreSQL backup restore (`pg_restore`).
