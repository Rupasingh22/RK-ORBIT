export function statusVariant(status: string): 'success' | 'warning' | 'danger' | 'info' | 'default' {
  switch (status.toLowerCase()) {
    case 'healthy':
    case 'succeeded':
    case 'connected':
    case 'approved':
    case 'resolved':
    case 'ok':
    case 'dry_run_completed':
      return 'success'
    case 'warning':
    case 'pending':
    case 'acknowledged':
    case 'medium':
      return 'warning'
    case 'degraded':
    case 'failed':
    case 'critical':
    case 'rejected':
    case 'error':
    case 'high':
      return 'danger'
    case 'running':
    case 'open':
      return 'info'
    default:
      return 'default'
  }
}
