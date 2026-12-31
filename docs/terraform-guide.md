# RK-ORBIT — Terraform Infrastructure Guide

> **Classification:** Optional / Additional Portfolio Enhancement (SRS Section 7 notes Terraform as optional).

Declarative AWS infrastructure lives in `terraform/` and provisions:
- VPC with two private subnets (`aws_vpc`, `aws_subnet`)
- Restricted DB security group (`aws_security_group`)
- Encrypted, non-public RDS PostgreSQL 16 (`aws_db_instance`)
- CloudWatch API log group with configurable retention
- Encrypted, versioned, public-access-blocked S3 audit archive bucket
- Least-privilege **read-only** IAM policy (`aws_iam_policy.readonly_discovery`) for discovery & Cost Explorer

## Validation (Zero AWS Credentials Required)

```powershell
Set-Location D:\new-project\RK-ORBIT\terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

## Safe Rollout Workflow
1. Copy `terraform.tfvars.example` to `terraform.tfvars`.
2. Supply `db_password` via `TF_VAR_db_password` or a secrets manager (never commit).
3. Run `terraform plan` and obtain explicit human review before any `terraform apply`.
