from enum import Enum


class RoleName(str, Enum):
    ADMIN = "admin"
    CLOUD_ENGINEER = "cloud_engineer"
    FINOPS = "finops"
    SRE = "sre"
    VIEWER = "viewer"


class Permission(str, Enum):
    # Inventory & Accounts
    ACCOUNTS_READ = "accounts:read"
    ACCOUNTS_WRITE = "accounts:write"
    RESOURCES_READ = "resources:read"
    RESOURCES_SYNC = "resources:sync"
    # Monitoring & Alerts
    MONITORING_READ = "monitoring:read"
    ALERTS_MANAGE = "alerts:manage"
    # FinOps
    FINOPS_READ = "finops:read"
    BUDGETS_WRITE = "budgets:write"
    # Deployments & Templates
    DEPLOYMENTS_READ = "deployments:read"
    DEPLOYMENTS_WRITE = "deployments:write"
    TEMPLATES_READ = "templates:read"
    TEMPLATES_WRITE = "templates:write"
    # AI Assistant
    AI_READ = "ai:read"
    # Approvals & Change Plans
    CHANGES_READ = "changes:read"
    CHANGES_PROPOSE = "changes:propose"
    CHANGES_APPROVE = "changes:approve"
    CHANGES_EXECUTE_DRYRUN = "changes:execute_dryrun"
    # Admin & Audit
    AUDIT_READ = "audit:read"
    USERS_MANAGE = "users:manage"
    SETTINGS_MANAGE = "settings:manage"


ROLE_PERMISSIONS: dict[RoleName, set[Permission]] = {
    RoleName.ADMIN: set(Permission),
    RoleName.CLOUD_ENGINEER: {
        Permission.ACCOUNTS_READ,
        Permission.ACCOUNTS_WRITE,
        Permission.RESOURCES_READ,
        Permission.RESOURCES_SYNC,
        Permission.MONITORING_READ,
        Permission.ALERTS_MANAGE,
        Permission.FINOPS_READ,
        Permission.DEPLOYMENTS_READ,
        Permission.DEPLOYMENTS_WRITE,
        Permission.TEMPLATES_READ,
        Permission.TEMPLATES_WRITE,
        Permission.AI_READ,
        Permission.CHANGES_READ,
        Permission.CHANGES_PROPOSE,
        Permission.CHANGES_EXECUTE_DRYRUN,
        Permission.AUDIT_READ,
    },
    RoleName.FINOPS: {
        Permission.ACCOUNTS_READ,
        Permission.RESOURCES_READ,
        Permission.MONITORING_READ,
        Permission.FINOPS_READ,
        Permission.BUDGETS_WRITE,
        Permission.AI_READ,
        Permission.CHANGES_READ,
        Permission.CHANGES_PROPOSE,
        Permission.AUDIT_READ,
    },
    RoleName.SRE: {
        Permission.ACCOUNTS_READ,
        Permission.RESOURCES_READ,
        Permission.RESOURCES_SYNC,
        Permission.MONITORING_READ,
        Permission.ALERTS_MANAGE,
        Permission.FINOPS_READ,
        Permission.DEPLOYMENTS_READ,
        Permission.TEMPLATES_READ,
        Permission.AI_READ,
        Permission.CHANGES_READ,
        Permission.CHANGES_PROPOSE,
        Permission.CHANGES_APPROVE,
        Permission.CHANGES_EXECUTE_DRYRUN,
        Permission.AUDIT_READ,
    },
    RoleName.VIEWER: {
        Permission.ACCOUNTS_READ,
        Permission.RESOURCES_READ,
        Permission.MONITORING_READ,
        Permission.FINOPS_READ,
        Permission.DEPLOYMENTS_READ,
        Permission.TEMPLATES_READ,
        Permission.AI_READ,
        Permission.CHANGES_READ,
    },
}


def has_permission(role: str, permission: Permission) -> bool:
    try:
        role_enum = RoleName(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role_enum, set())


def list_permissions_for_role(role: str) -> list[str]:
    try:
        role_enum = RoleName(role)
    except ValueError:
        return []
    return sorted(p.value for p in ROLE_PERMISSIONS.get(role_enum, set()))
