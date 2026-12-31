import { useEffect, useState } from 'react'
import { apiRequest } from '../lib/api'
import { formatRelativeTime } from '../lib/utils'
import type { AuditLogItem } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

export function AdminAuditPage() {
  const [logs, setLogs] = useState<AuditLogItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      setLogs(await apiRequest<AuditLogItem[]>('/admin/audit?limit=100'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load audit logs (check role permissions).')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    apiRequest<AuditLogItem[]>('/admin/audit?limit=100')
      .then((res) => {
        if (!cancelled) {
          setLogs(res)
          setError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unable to load audit logs (check role permissions).')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) return <LoadingState label="Loading audit trail…" />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Administration & Audit"
        subtitle="Immutable tenant-scoped operational audit trail"
      />

      <div className="panel overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-navy-950/70 uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {logs.map((l) => (
                <tr key={l.id} className="hover:bg-navy-800/40">
                  <td className="px-4 py-3 text-slate-400">{formatRelativeTime(l.created_at)}</td>
                  <td className="px-4 py-3 text-slate-200">{l.actor_email}</td>
                  <td className="px-4 py-3">
                    <Badge variant="info">{l.actor_role}</Badge>
                  </td>
                  <td className="px-4 py-3 font-mono text-cyan-300">{l.action}</td>
                  <td className="px-4 py-3 text-slate-300">{l.resource_type}</td>
                  <td className="px-4 py-3">
                    <Badge variant={l.outcome === 'success' ? 'success' : 'danger'}>{l.outcome}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
