# RK-ORBIT — Testing Guide

## Backend Tests (PostgreSQL 16)
Tests enforce a safety guard (`_assert_safe_test_url`) that refuses to run if `TEST_DATABASE_URL == DATABASE_URL` or the database name does not contain `test`.

```powershell
Set-Location D:\new-project\RK-ORBIT\backend
.\.venv\Scripts\pytest.exe -v
```

## Frontend Checks
```powershell
Set-Location D:\new-project\RK-ORBIT\frontend
npx tsc --noEmit
npm run lint
npm run build
```

## Infrastructure Validation
```powershell
# Docker Compose config validation
docker compose -f docker-compose.yml config --quiet

# Kubernetes Kustomize validation
kubectl kustomize k8s

# Terraform validation (no AWS credentials needed)
Set-Location D:\new-project\RK-ORBIT\terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

## PostgreSQL Backup & Restore Test
```powershell
pg_dump -h 127.0.0.1 -U rk_orbit_app -Fc rk_orbit_dev > rk_orbit_backup.dump
pg_restore -h 127.0.0.1 -U rk_orbit_app -d rk_orbit_dev --clean rk_orbit_backup.dump
```
