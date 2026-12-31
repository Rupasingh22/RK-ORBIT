from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TenantScopedMixin, TimestampMixin, new_id, utc_now


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Role(Base, TimestampMixin):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission", name="uq_role_permission"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    role_id: Mapped[str] = mapped_column(String(36), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission: Mapped[str] = mapped_column(String(80), nullable=False)


class User(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="viewer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CloudAccount(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "cloud_accounts"
    __table_args__ = (UniqueConstraint("tenant_id", "external_account_id", "provider", name="uq_tenant_account"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)  # synthetic | aws
    external_account_id: Mapped[str] = mapped_column(String(120), nullable=False)
    default_region: Mapped[str] = mapped_column(String(40), default="us-east-1", nullable=False)
    credential_ref: Mapped[str] = mapped_column(String(255), default="synthetic://local-demo", nullable=False)
    read_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="connected", nullable=False)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Environment(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "environments"
    __table_args__ = (UniqueConstraint("tenant_id", "cloud_account_id", "slug", name="uq_env_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    cloud_account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cloud_accounts.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(40), nullable=False)  # prod | staging | dev
    is_production: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    region: Mapped[str] = mapped_column(String(40), default="us-east-1", nullable=False)


class CloudResource(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "cloud_resources"
    __table_args__ = (
        UniqueConstraint("tenant_id", "cloud_account_id", "external_id", name="uq_tenant_resource"),
        Index("ix_resources_filter", "tenant_id", "provider", "resource_type", "region"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    cloud_account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cloud_accounts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    environment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("environments.id", ondelete="SET NULL"), nullable=True
    )
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="aws", nullable=False)
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)  # compute | storage | network | database | kubernetes
    service: Mapped[str] = mapped_column(String(64), nullable=False)  # EC2 | S3 | VPC | RDS | EKS | ElastiCache
    region: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="healthy", nullable=False)  # healthy | degraded | stopped | warning
    environment_slug: Mapped[str] = mapped_column(String(40), default="prod", nullable=False)
    cpu_util: Mapped[float | None] = mapped_column(Float, nullable=True)
    memory_util: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tags: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)
    last_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ResourceRelationship(Base, TenantScopedMixin):
    __tablename__ = "resource_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_resource_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_resource_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="CASCADE"), index=True, nullable=False
    )
    relation_type: Mapped[str] = mapped_column(String(64), nullable=False)  # depends_on | connects_to | routes_to | stores_in | hosted_in
    discovery_method: Mapped[str] = mapped_column(String(32), default="inferred", nullable=False)  # provider_reported | inferred
    confidence: Mapped[float] = mapped_column(Float, default=0.85, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MetricPoint(Base, TenantScopedMixin):
    __tablename__ = "metrics"
    __table_args__ = (Index("ix_metrics_lookup", "tenant_id", "resource_id", "metric_name", "timestamp"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    resource_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="CASCADE"), nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)  # cpu_percent | memory_percent | latency_ms | availability_percent | network_mbps
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AlertRule(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "alert_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    operator: Mapped[str] = mapped_column(String(8), default=">", nullable=False)  # > | >= | < | <=
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="warning", nullable=False)  # critical | high | warning | info
    resource_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Alert(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    rule_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("alert_rules.id", ondelete="SET NULL"), nullable=True
    )
    resource_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="warning", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)  # open | acknowledged | resolved
    metric_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)


class CostRecord(Base, TenantScopedMixin):
    __tablename__ = "cost_records"
    __table_args__ = (Index("ix_cost_period", "tenant_id", "usage_date", "service"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    cloud_account_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cloud_accounts.id", ondelete="SET NULL"), nullable=True
    )
    resource_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="SET NULL"), nullable=True
    )
    usage_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    service: Mapped[str] = mapped_column(String(64), nullable=False)
    region: Mapped[str] = mapped_column(String(40), nullable=False)
    environment_slug: Mapped[str] = mapped_column(String(40), default="prod", nullable=False)
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Budget(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "budgets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    environment_slug: Mapped[str] = mapped_column(String(40), default="all", nullable=False)
    monthly_limit_usd: Mapped[float] = mapped_column(Float, nullable=False)
    warning_threshold_pct: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    critical_threshold_pct: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    current_spend_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)


class Deployment(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "deployments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    service_name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    environment_slug: Mapped[str] = mapped_column(String(40), default="prod", nullable=False)
    resource_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="succeeded", nullable=False)  # succeeded | failed | running | rolled_back
    deployed_by: Mapped[str] = mapped_column(String(120), nullable=False)
    rollback_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    change_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    data_source: Mapped[str] = mapped_column(String(32), default="synthetic", nullable=False)


class InfrastructureTemplate(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "infrastructure_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="compute", nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="aws", nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_format: Mapped[str] = mapped_column(String(24), default="json", nullable=False)
    template_body: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    validation_errors: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[str] = mapped_column(String(120), default="system", nullable=False)


class ChangePlan(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "change_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_resource_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cloud_resources.id", ondelete="SET NULL"), nullable=True
    )
    target_resource_name: Mapped[str] = mapped_column(String(160), nullable=False)
    environment_slug: Mapped[str] = mapped_column(String(40), default="staging", nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)  # resize_instance | scale_replicas | update_policy | adjust_retention | stop_idle
    proposed_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    impact_preview: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risk_level: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)  # low | medium | high | critical
    rollback_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    policy_checks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | approved | rejected | expired | dry_run_completed
    source: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)  # manual | ai_draft
    requested_by: Mapped[str] = mapped_column(String(120), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dry_run_result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Approval(Base, TenantScopedMixin):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    change_plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("change_plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reviewer_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reviewer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(40), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)  # approved | rejected
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLog(Base, TenantScopedMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_tenant_created", "tenant_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(40), default="system", nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    outcome: Mapped[str] = mapped_column(String(24), default="success", nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AIConversation(Base, TimestampMixin, TenantScopedMixin):
    __tablename__ = "ai_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), default="New Investigation", nullable=False)
    messages: Mapped[list["AIMessage"]] = relationship(
        "AIMessage", back_populates="conversation", cascade="all, delete-orphan", order_by="AIMessage.created_at"
    )


class AIMessage(Base, TenantScopedMixin):
    __tablename__ = "ai_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    conversation: Mapped[AIConversation] = relationship("AIConversation", back_populates="messages")
