from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.permissions import ROLE_PERMISSIONS, RoleName
from app.core.security import hash_password
from app.db.models import (
    AlertRule,
    Budget,
    ChangePlan,
    CloudAccount,
    CloudResource,
    CostRecord,
    Deployment,
    InfrastructureTemplate,
    Role,
    RolePermission,
    Tenant,
    User,
)
from app.services.approvals import evaluate_policy_checks
from app.services.audit import record_audit
from app.services.inventory import sync_cloud_account
from app.services.monitoring import collect_synthetic_metrics
from app.services.templates import validate_template_body

ROLE_DESCRIPTIONS = {
    RoleName.ADMIN: "Full platform administration, user management, approvals, and audit access.",
    RoleName.CLOUD_ENGINEER: "Cloud account sync, inventory, deployments, templates, and dry-run plans.",
    RoleName.FINOPS: "Cost analytics, budgets, optimization recommendations, and cost change proposals.",
    RoleName.SRE: "Monitoring, alerts, incident response, approvals, and dry-run verification.",
    RoleName.VIEWER: "Read-only visibility into authorized cloud resources, metrics, costs, and plans.",
}


async def ensure_roles(db: AsyncSession) -> None:
    for role_enum, perms in ROLE_PERMISSIONS.items():
        existing = (
            await db.execute(select(Role).where(Role.name == role_enum.value))
        ).scalars().first()
        if not existing:
            existing = Role(name=role_enum.value, description=ROLE_DESCRIPTIONS[role_enum])
            db.add(existing)
            await db.flush()
        existing_perms = {
            rp.permission
            for rp in (
                await db.execute(select(RolePermission).where(RolePermission.role_id == existing.id))
            ).scalars().all()
        }
        for p in perms:
            if p.value not in existing_perms:
                db.add(RolePermission(role_id=existing.id, permission=p.value))
    await db.flush()


async def seed_demo_data(db: AsyncSession) -> dict[str, object]:
    """Idempotently seed synthetic demo infrastructure for local development."""
    await ensure_roles(db)

    slug = settings.demo_tenant_name.lower().replace(" ", "-")
    tenant = (await db.execute(select(Tenant).where(Tenant.slug == slug))).scalars().first()
    if not tenant:
        tenant = Tenant(name=settings.demo_tenant_name, slug=slug)
        db.add(tenant)
        await db.flush()

    admin_created = False
    if settings.demo_admin_password and settings.demo_admin_password != "CHANGE_ME_ON_FIRST_RUN":
        admin = (
            await db.execute(select(User).where(User.email == settings.demo_admin_email))
        ).scalars().first()
        if not admin:
            db.add(
                User(
                    tenant_id=tenant.id,
                    email=settings.demo_admin_email,
                    full_name="Platform Admin",
                    password_hash=hash_password(settings.demo_admin_password),
                    role=RoleName.ADMIN.value,
                    is_active=True,
                )
            )
            admin_created = True
            await db.flush()

    # Check if synthetic cloud account already exists
    account = (
        await db.execute(
            select(CloudAccount).where(
                CloudAccount.tenant_id == tenant.id,
                CloudAccount.provider == "synthetic",
            )
        )
    ).scalars().first()
    if not account:
        account = CloudAccount(
            tenant_id=tenant.id,
            name="Acme AWS Prod & Non-Prod (Synthetic)",
            provider="synthetic",
            external_account_id="123456789012",
            default_region="us-east-1",
            credential_ref="synthetic://local-demo",
            read_only=True,
            status="connected",
            data_source="synthetic",
        )
        db.add(account)
        await db.flush()
        await sync_cloud_account(db, account)

    # Alert rules
    existing_rules = (
        await db.execute(select(AlertRule).where(AlertRule.tenant_id == tenant.id))
    ).scalars().all()
    if not existing_rules:
        db.add_all(
            [
                AlertRule(
                    tenant_id=tenant.id,
                    name="High CPU Utilization",
                    metric_name="cpu_percent",
                    operator=">",
                    threshold=82.0,
                    severity="high",
                ),
                AlertRule(
                    tenant_id=tenant.id,
                    name="Critical Database CPU",
                    metric_name="cpu_percent",
                    operator=">",
                    threshold=88.0,
                    severity="critical",
                    resource_type="database",
                ),
                AlertRule(
                    tenant_id=tenant.id,
                    name="High Memory Pressure",
                    metric_name="memory_percent",
                    operator=">",
                    threshold=85.0,
                    severity="warning",
                ),
            ]
        )
        await db.flush()
        await collect_synthetic_metrics(db, tenant.id, points_per_resource=12)

    resources = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == tenant.id))
    ).scalars().all()
    res_by_name = {r.name: r for r in resources}

    # Cost records (30 days synthetic billing)
    existing_costs = (
        await db.execute(select(CostRecord).where(CostRecord.tenant_id == tenant.id).limit(1))
    ).scalars().first()
    if not existing_costs:
        today = datetime.now(timezone.utc).date()
        for day_offset in range(29, -1, -1):
            usage_date = (today - timedelta(days=day_offset)).isoformat()
            # Deliberate realistic spike 3 days ago to exercise anomaly detection
            spike = 1.48 if day_offset == 3 else 1.0
            for r in resources:
                daily = (r.monthly_cost_usd / 30.0) * (0.94 + ((day_offset % 5) * 0.03))
                if r.service in ("RDS", "EKS"):
                    daily *= spike
                db.add(
                    CostRecord(
                        tenant_id=tenant.id,
                        cloud_account_id=account.id,
                        resource_id=r.id,
                        usage_date=usage_date,
                        service=r.service,
                        region=r.region,
                        environment_slug=r.environment_slug,
                        amount_usd=round(daily, 2),
                        currency="USD",
                        data_source="synthetic",
                    )
                )
        await db.flush()

    # Budgets
    existing_budgets = (
        await db.execute(select(Budget).where(Budget.tenant_id == tenant.id))
    ).scalars().all()
    if not existing_budgets:
        db.add_all(
            [
                Budget(
                    tenant_id=tenant.id,
                    name="Monthly Cloud Platform Total",
                    environment_slug="all",
                    monthly_limit_usd=7500.0,
                    warning_threshold_pct=80.0,
                    critical_threshold_pct=100.0,
                    data_source="synthetic",
                ),
                Budget(
                    tenant_id=tenant.id,
                    name="Production Workloads Budget",
                    environment_slug="prod",
                    monthly_limit_usd=6000.0,
                    warning_threshold_pct=80.0,
                    critical_threshold_pct=100.0,
                    data_source="synthetic",
                ),
                Budget(
                    tenant_id=tenant.id,
                    name="Non-Prod & Sandbox Budget",
                    environment_slug="dev",
                    monthly_limit_usd=400.0,
                    warning_threshold_pct=75.0,
                    critical_threshold_pct=100.0,
                    data_source="synthetic",
                ),
            ]
        )

    # Deployments
    existing_deps = (
        await db.execute(select(Deployment).where(Deployment.tenant_id == tenant.id))
    ).scalars().all()
    if not existing_deps:
        api_res = res_by_name.get("api-gateway-node-01")
        eks_res = res_by_name.get("orbit-prod-eks")
        db.add_all(
            [
                Deployment(
                    tenant_id=tenant.id,
                    service_name="orbit-api-gateway",
                    version="v2.14.3",
                    environment_slug="prod",
                    resource_id=api_res.id if api_res else None,
                    status="succeeded",
                    deployed_by="release-bot@rk-orbit.local",
                    rollback_ref="v2.14.2",
                    commit_sha="a8f3c19",
                    change_summary="Improved connection pooling and TLS 1.3 keepalive tuning.",
                    config_snapshot={"replicas": 4, "max_conn": 2000, "timeout_ms": 4500},
                    data_source="synthetic",
                ),
                Deployment(
                    tenant_id=tenant.id,
                    service_name="orbit-batch-worker",
                    version="v1.9.0",
                    environment_slug="prod",
                    resource_id=eks_res.id if eks_res else None,
                    status="succeeded",
                    deployed_by="sre-lead@rk-orbit.local",
                    rollback_ref="v1.8.6",
                    commit_sha="4d7e2b1",
                    change_summary="Enabled concurrent metric ingestion batches.",
                    config_snapshot={"concurrency": 12, "batch_size": 250},
                    data_source="synthetic",
                ),
                Deployment(
                    tenant_id=tenant.id,
                    service_name="orbit-finops-pipeline",
                    version="v0.12.1-rc2",
                    environment_slug="staging",
                    resource_id=None,
                    status="failed",
                    deployed_by="ci@rk-orbit.local",
                    rollback_ref="v0.12.0",
                    commit_sha="9c10fe4",
                    change_summary="Schema mismatch during synthetic billing rollup validation.",
                    config_snapshot={"window_days": 30},
                    data_source="synthetic",
                ),
            ]
        )

    # Infrastructure Templates
    existing_tpl = (
        await db.execute(select(InfrastructureTemplate).where(InfrastructureTemplate.tenant_id == tenant.id))
    ).scalars().all()
    if not existing_tpl:
        tpl_specs = [
            (
                "Hardened Multi-AZ Postgres RDS",
                "database",
                {
                    "version": "1.0.0",
                    "resources": {
                        "rds_instance": {
                            "engine": "postgres",
                            "engine_version": "16.4",
                            "multi_az": True,
                            "storage_encrypted": True,
                            "backup_retention_days": 14,
                            "credentials_ref": "secrets-manager://db/prod/primary",
                        }
                    },
                },
            ),
            (
                "Private App VPC Blueprint",
                "network",
                {
                    "version": "1.2.0",
                    "resources": {
                        "vpc": {"cidr": "10.30.0.0/16", "enable_dns_hostnames": True},
                        "subnets": {"public": 2, "private": 4},
                        "nat_gateways": 2,
                    },
                },
            ),
            (
                "S3 Log Archive with Lifecycle",
                "storage",
                {
                    "version": "1.0.0",
                    "resources": {
                        "bucket": {
                            "encryption": "SSE-KMS",
                            "block_public_access": True,
                            "lifecycle_rules": [{"transition_to_glacier_days": 30, "expire_days": 365}],
                        }
                    },
                },
            ),
        ]
        for name, cat, body in tpl_specs:
            valid, errs = validate_template_body(body)
            db.add(
                InfrastructureTemplate(
                    tenant_id=tenant.id,
                    name=name,
                    category=cat,
                    provider="aws",
                    version=body["version"],
                    description=f"Reusable {cat} blueprint with no embedded secrets.",
                    content_format="json",
                    template_body=body,
                    is_valid=valid,
                    validation_errors=errs,
                    created_by="system",
                )
            )

    # Change Plans (Pending + AI draft examples)
    existing_plans = (
        await db.execute(select(ChangePlan).where(ChangePlan.tenant_id == tenant.id))
    ).scalars().all()
    if not existing_plans:
        idle_res = res_by_name.get("dev-sandbox-idle-01")
        eu_db = res_by_name.get("orbit-eu-analytics-db")
        now = datetime.now(timezone.utc)
        risk1, checks1 = evaluate_policy_checks(
            environment_slug="dev",
            action_type="stop_idle",
            rollback_notes="Restart instance i-0f81e2c3a4b5d6009 from EBS snapshot if sandbox work resumes.",
            source="ai_draft",
        )
        risk2, checks2 = evaluate_policy_checks(
            environment_slug="prod",
            action_type="resize_instance",
            rollback_notes="Modify DB instance class back to db.r6g.xlarge during maintenance window.",
            source="manual",
        )
        db.add_all(
            [
                ChangePlan(
                    tenant_id=tenant.id,
                    title="Schedule-stop idle dev sandbox instance",
                    description="dev-sandbox-idle-01 averaged 2.1% CPU over the last 19 days.",
                    target_resource_id=idle_res.id if idle_res else None,
                    target_resource_name="dev-sandbox-idle-01",
                    environment_slug="dev",
                    action_type="stop_idle",
                    proposed_params={"schedule": "weeknights-and-weekends", "estimated_savings_usd": 111.6},
                    impact_preview="Non-production sandbox paused off-hours. No customer traffic impact.",
                    risk_level=risk1,
                    rollback_notes="Restart instance i-0f81e2c3a4b5d6009 from EBS snapshot if sandbox work resumes.",
                    policy_checks=checks1,
                    status="pending",
                    source="ai_draft",
                    requested_by="ai-assistant (draft)",
                    expires_at=now + timedelta(hours=24),
                ),
                ChangePlan(
                    tenant_id=tenant.id,
                    title="Scale up EU analytics RDS instance class",
                    description="CPU sustained above 90% on orbit-eu-analytics-db.",
                    target_resource_id=eu_db.id if eu_db else None,
                    target_resource_name="orbit-eu-analytics-db",
                    environment_slug="prod",
                    action_type="resize_instance",
                    proposed_params={"from_class": "db.r6g.xlarge", "to_class": "db.r6g.2xlarge", "multi_az_failover": True},
                    impact_preview="Brief Multi-AZ failover (~30-60s). Production live writes remain disabled; dry-run only.",
                    risk_level=risk2,
                    rollback_notes="Modify DB instance class back to db.r6g.xlarge during maintenance window.",
                    policy_checks=checks2,
                    status="pending",
                    source="manual",
                    requested_by="sre-lead@rk-orbit.local",
                    expires_at=now + timedelta(hours=12),
                ),
            ]
        )

    await record_audit(
        db,
        tenant_id=tenant.id,
        actor_email="system@rk-orbit.local",
        actor_role="system",
        action="seed.bootstrap",
        resource_type="tenant",
        resource_id=tenant.id,
        details={"data_source": "synthetic", "admin_created": admin_created},
    )
    await db.commit()
    return {"tenant_id": tenant.id, "admin_created": admin_created, "resources": len(resources)}
