import { useEffect, useState } from 'react'
import { Plug, ShieldCheck } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { statusVariant } from '../lib/status'
import type { CloudAccount } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

export function SettingsPage() {
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null)
  const [accounts, setAccounts] = useState<CloudAccount[]>([])
  const [testMsg, setTestMsg] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const [s, a] = await Promise.all([
        apiRequest<Record<string, unknown>>('/admin/settings'),
        apiRequest<CloudAccount[]>('/accounts'),
      ])
      setSettings(s)
      setAccounts(a)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load settings')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([
      apiRequest<Record<string, unknown>>('/admin/settings'),
      apiRequest<CloudAccount[]>('/accounts'),
    ])
      .then(([s, a]) => {
        if (!cancelled) {
          setSettings(s)
          setAccounts(a)
          setError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load settings')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const testConnection = async (id: string) => {
    setTestMsg(null)
    try {
      const res = await apiRequest<{ message: string }>(`/accounts/${id}/test`, { method: 'POST' })
      setTestMsg(res.message)
    } catch (err) {
      setTestMsg(err instanceof Error ? err.message : 'Connection test failed')
    }
  }

  if (loading) return <LoadingState label="Loading platform settings…" />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Settings & Connectors"
        subtitle="Runtime safety switches, cloud account connectors & database backend status"
      />

      {testMsg && (
        <div className="mb-4 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {testMsg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="panel p-5">
          <div className="mb-4 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-semibold text-white">Runtime Safety Configuration</h2>
          </div>
          <dl className="space-y-2.5 text-xs">
            {settings &&
              Object.entries(settings).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-950/70 px-3 py-2">
                  <dt className="font-mono text-slate-400">{k}</dt>
                  <dd className="font-medium text-slate-100">{String(v)}</dd>
                </div>
              ))}
          </dl>
        </div>

        <div className="panel p-5">
          <div className="mb-4 flex items-center gap-2">
            <Plug className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-semibold text-white">Connected Cloud Accounts</h2>
          </div>
          <div className="space-y-3">
            {accounts.map((a) => (
              <div key={a.id} className="rounded-lg border border-slate-800 bg-navy-950/70 p-4 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-medium text-white">{a.name}</p>
                  <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
                </div>
                <p className="mt-1 font-mono text-slate-400">
                  {a.provider} · {a.external_account_id} · {a.default_region}
                </p>
                <div className="mt-3 flex items-center justify-between">
                  <Badge variant="cyan">{a.data_source}</Badge>
                  <button onClick={() => testConnection(a.id)} className="btn-secondary text-xs">
                    Test Connection
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
