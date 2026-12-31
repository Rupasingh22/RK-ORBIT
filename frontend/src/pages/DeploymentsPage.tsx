import { useEffect, useState } from 'react'
import { GitBranch, RotateCcw } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { statusVariant } from '../lib/status'
import { formatRelativeTime } from '../lib/utils'
import type { DeploymentItem } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

export function DeploymentsPage() {
  const [items, setItems] = useState<DeploymentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      setItems(await apiRequest<DeploymentItem[]>('/deployments'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load deployments')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    apiRequest<DeploymentItem[]>('/deployments')
      .then((res) => {
        if (!cancelled) setItems(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load deployments')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) return <LoadingState label="Loading deployment history…" />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Deployment & Change Center"
        subtitle="Release history, application versions, configuration snapshots & rollback references"
        dataSource={items[0]?.data_source}
      />

      <div className="space-y-3">
        {items.map((d) => (
          <div key={d.id} className="panel p-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <GitBranch className="h-4 w-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">{d.service_name}</h3>
                  <Badge variant="info">{d.version}</Badge>
                  <Badge variant={statusVariant(d.status)}>{d.status}</Badge>
                  <Badge variant="default">{d.environment_slug}</Badge>
                </div>
                <p className="mt-2 text-xs text-slate-300">{d.change_summary || 'No summary provided.'}</p>
                <div className="mt-2 flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
                  <span>By: {d.deployed_by}</span>
                  {d.commit_sha && <span className="font-mono">SHA: {d.commit_sha}</span>}
                  {d.rollback_ref && (
                    <span className="flex items-center gap-1 text-amber-300">
                      <RotateCcw className="h-3 w-3" /> Rollback: {d.rollback_ref}
                    </span>
                  )}
                  <span>{formatRelativeTime(d.created_at)}</span>
                </div>
              </div>
            </div>
            {Object.keys(d.config_snapshot).length > 0 && (
              <pre className="mt-3 overflow-x-auto rounded-lg border border-slate-800 bg-navy-950 p-3 font-mono text-[11px] text-cyan-200">
                {JSON.stringify(d.config_snapshot, null, 2)}
              </pre>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
