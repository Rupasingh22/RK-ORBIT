export interface UserProfile {
  id: string
  tenant_id: string
  email: string
  full_name: string
  role: 'admin' | 'cloud_engineer' | 'finops' | 'sre' | 'viewer'
  permissions: string[]
  is_active: boolean
  last_login_at: string | null
}

export interface AuthResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: UserProfile
}

export interface OverviewSummary {
  total_resources: number
  healthy_resources: number
  warning_resources: number
  degraded_resources: number
  open_alerts: number
  critical_alerts: number
  avg_cpu_util: number
  monthly_run_rate_usd: number
  by_type: { type: string; count: number }[]
  by_region: { region: string; count: number }[]
  data_source: string
  last_synced_at: string | null
}

export interface CloudResource {
  id: string
  cloud_account_id: string
  external_id: string
  name: string
  provider: string
  resource_type: string
  service: string
  region: string
  status: string
  environment_slug: string
  cpu_util: number | null
  memory_util: number | null
  monthly_cost_usd: number
  tags: Record<string, string>
  metadata: Record<string, unknown>
  data_source: string
  last_synced_at: string | null
  relationships?: {
    id: string
    source_resource_id: string
    target_resource_id: string
    relation_type: string
    discovery_method: string
    confidence: number
  }[]
}

export interface CloudAccount {
  id: string
  name: string
  provider: string
  external_account_id: string
  default_region: string
  credential_ref: string
  read_only: boolean
  status: string
  data_source: string
  last_synced_at: string | null
  last_sync_error: string | null
}

export interface InfraMapData {
  nodes: {
    id: string
    name: string
    external_id: string
    resource_type: string
    service: string
    region: string
    environment: string
    status: string
    cpu_util: number | null
    monthly_cost_usd: number
    data_source: string
  }[]
  edges: {
    id: string
    source: string
    target: string
    relation_type: string
    discovery_method: 'provider_reported' | 'inferred'
    confidence: number
  }[]
}

export interface AlertItem {
  id: string
  resource_id: string | null
  title: string
  description: string
  severity: string
  status: string
  metric_name: string | null
  metric_value: number | null
  threshold_value: number | null
  assigned_to: string | null
  acknowledged_by: string | null
  resolved_by: string | null
  acknowledged_at: string | null
  resolved_at: string | null
  data_source: string
  created_at: string
}

export interface AlertRule {
  id: string
  name: string
  metric_name: string
  operator: string
  threshold: number
  severity: string
  resource_type: string | null
  enabled: boolean
}

export interface MetricSeriesResponse {
  metric_name: string
  unit: string
  data_source: string
  points: {
    timestamp: string
    resource_id: string
    resource_name: string
    value: number
    unit: string
    data_source: string
  }[]
}

export interface FinOpsSummary {
  total_spend_usd: number
  currency: string
  data_source: string
  by_service: { service: string; amount_usd: number }[]
  by_region: { region: string; amount_usd: number }[]
  by_environment: { environment: string; amount_usd: number }[]
  daily_trend: { date: string; amount_usd: number }[]
  budgets: {
    id: string
    name: string
    environment_slug: string
    monthly_limit_usd: number
    current_spend_usd: number
    utilization_pct: number
    warning_threshold_pct: number
    critical_threshold_pct: number
    status: string
    data_source: string
  }[]
  anomalies: {
    date: string
    amount_usd: number
    baseline_usd: number
    deviation_pct: number
    severity: string
    reason: string
  }[]
  idle_resources: {
    resource_id: string
    name: string
    service: string
    region: string
    environment: string
    cpu_util: number
    memory_util: number | null
    monthly_cost_usd: number
    data_source: string
  }[]
  recommendations: {
    id: string
    resource_id: string
    resource_name: string
    category: string
    title: string
    rationale: string
    estimated_monthly_savings_usd: number
    assumptions: string
    confidence: string
    data_source: string
  }[]
  estimated_monthly_savings_usd: number
}

export interface DeploymentItem {
  id: string
  service_name: string
  version: string
  environment_slug: string
  status: string
  deployed_by: string
  rollback_ref: string | null
  commit_sha: string | null
  change_summary: string
  config_snapshot: Record<string, unknown>
  data_source: string
  created_at: string
}

export interface InfraTemplate {
  id: string
  name: string
  category: string
  provider: string
  version: string
  description: string
  content_format: string
  template_body: Record<string, unknown>
  is_valid: boolean
  validation_errors: string[]
  created_by: string
  created_at: string
}

export interface ChangePlan {
  id: string
  title: string
  description: string
  target_resource_id: string | null
  target_resource_name: string
  environment_slug: string
  action_type: string
  proposed_params: Record<string, unknown>
  impact_preview: string
  risk_level: string
  rollback_notes: string
  policy_checks: { rule: string; passed: boolean; severity: string; message: string }[]
  status: string
  source: string
  requested_by: string
  expires_at: string
  dry_run_result: Record<string, unknown> | null
  executed_at: string | null
  created_at: string
  approvals: {
    id: string
    reviewer_email: string
    reviewer_role: string
    decision: string
    comment: string
    decided_at: string
  }[]
}

export interface AuditLogItem {
  id: string
  actor_email: string
  actor_role: string
  action: string
  resource_type: string
  resource_id: string | null
  outcome: string
  details: Record<string, unknown>
  created_at: string
}
