import { useEffect, useState } from 'react'
import { RefreshCw, Search, X } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { useAuth } from '../lib/auth-context'
import { statusVariant } from '../lib/status'
import { formatRelativeTime, formatUsd } from '../lib/utils'
import type { CloudAccount, CloudResource } from '../types'
import { Badge, EmptyState, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

interface ResourceListResponse {
  items: CloudResource[]
  total: number
  facets: {
    regions: string[]
    resource_types: string[]
    environments: string[]
    statuses: string[]
  }
  data_source: string
}

export function ResourcesPage() {
  const { hasPermission } = useAuth()
  const [data, setData] = useState<ResourceListResponse | null>(null)
  const [accounts, setAccounts] = useState<CloudAccount[]>([])
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('all')
  const [regionFilter, setRegionFilter] = useState('all')
  const [envFilter, setEnvFilter] = useState('all')
  const [selected, setSelected] = useState<CloudResource | null>(null)
  const [syncing, setSyncing] = useState(false)
  const [syncMsg, setSyncMsg] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const qs = new URLSearchParams()
      if (typeFilter !== 'all') qs.set('resource_type', typeFilter)
      if (regionFilter !== 'all') qs.set('region', regionFilter)
      if (envFilter !== 'all') qs.set('environment', envFilter)
      if (search.trim()) qs.set('search', search.trim())
      const [res, accts] = await Promise.all([
        apiRequest<ResourceListResponse>(`/resources?${qs.toString()}`),
        apiRequest<CloudAccount[]>('/accounts'),
      ])
      setData(res)
      setAccounts(accts)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load resources')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    const qs = new URLSearchParams()
    if (typeFilter !== 'all') qs.set('resource_type', typeFilter)
    if (regionFilter !== 'all') qs.set('region', regionFilter)
    if (envFilter !== 'all') qs.set('environment', envFilter)
    Promise.all([
      apiRequest<ResourceListResponse>(`/resources?${qs.toString()}`),
      apiRequest<CloudAccount[]>('/accounts'),
    ])
      .then(([res, accts]) => {
        if (!cancelled) {
          setData(res)
          setAccounts(accts)
          setError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load resources')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [typeFilter, regionFilter, envFilter])

  const handleSync = async () => {
    if (!accounts.length) return
    setSyncing(true)
    setSyncMsg(null)
    try {
      const res = await apiRequest<{ created: number; updated: number; relationships: number }>(
        `/accounts/${accounts[0].id}/sync`,
        { method: 'POST' }
      )
      setSyncMsg(`Synced: ${res.created} created, ${res.updated} updated, ${res.relationships} relationships.`)
      await load()
    } catch (err) {
      setSyncMsg(err instanceof Error ? err.message : 'Sync failed')
    } finally {
      setSyncing(false)
    }
  }

  const openDetail = async (id: string) => {
    const detail = await apiRequest<CloudResource>(`/resources/${id}`)
    setSelected(detail)
  }

  return (
    <div>
      <PageHeader
        title="Resource Explorer"
        subtitle="Normalized compute, storage, network, database & Kubernetes inventory"
        dataSource={data?.data_source}
        actions={
          hasPermission('resources:sync') && (
            <button onClick={handleSync} disabled={syncing || !accounts.length} className="btn-primary">
              <RefreshCw className={`h-4 w-4 ${syncing ? 'animate-spin' : ''}`} />
              {syncing ? 'Syncing…' : 'Sync Inventory'}
            </button>
          )
        }
      />

      {syncMsg && (
        <div className="mb-4 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {syncMsg}
        </div>
      )}

      <div className="panel mb-4 grid grid-cols-1 gap-3 p-4 md:grid-cols-4">
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            className="input-field pl-9"
            placeholder="Search name, external ID, service or region…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
          />
        </div>
        <select className="input-field" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="all">All Categories</option>
          {data?.facets.resource_types.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <div className="flex gap-2">
          <select className="input-field" value={regionFilter} onChange={(e) => setRegionFilter(e.target.value)}>
            <option value="all">All Regions</option>
            {data?.facets.regions.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
          <select className="input-field" value={envFilter} onChange={(e) => setEnvFilter(e.target.value)}>
            <option value="all">All Envs</option>
            {data?.facets.environments.map((ev) => (
              <option key={ev} value={ev}>
                {ev}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No resources match your filters" description="Try clearing the search query or selecting all regions." />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-navy-950/70 text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">Service</th>
                  <th className="px-4 py-3">Region</th>
                  <th className="px-4 py-3">Env</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">CPU / Mem</th>
                  <th className="px-4 py-3 text-right">Est. Cost / mo</th>
                  <th className="px-4 py-3">Synced</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {data.items.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => openDetail(r.id)}
                    className="cursor-pointer transition hover:bg-navy-800/60"
                  >
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-100">{r.name}</p>
                      <p className="font-mono text-[11px] text-slate-500">{r.external_id}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant="default">{r.service}</Badge>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-300">{r.region}</td>
                    <td className="px-4 py-3 text-xs uppercase text-slate-300">{r.environment_slug}</td>
                    <td className="px-4 py-3">
                      <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      {r.cpu_util !== null ? `${r.cpu_util}% / ${r.memory_util ?? '—'}%` : 'N/A'}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-slate-200">
                      {formatUsd(r.monthly_cost_usd)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">{formatRelativeTime(r.last_synced_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {selected && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm" onClick={() => setSelected(null)}>
          <div
            className="h-full w-full max-w-md overflow-y-auto border-l border-slate-800 bg-navy-900 p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-lg font-semibold text-white">{selected.name}</h3>
                <p className="font-mono text-xs text-slate-400">{selected.external_id}</p>
              </div>
              <button onClick={() => setSelected(null)} className="rounded-lg p-1 text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Badge variant={statusVariant(selected.status)}>{selected.status}</Badge>
              <Badge variant="cyan">{selected.data_source}</Badge>
              <Badge variant="info">{selected.service}</Badge>
            </div>
            <dl className="mt-6 grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3">
                <dt className="text-slate-500">Region</dt>
                <dd className="mt-1 font-mono text-slate-200">{selected.region}</dd>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3">
                <dt className="text-slate-500">Environment</dt>
                <dd className="mt-1 uppercase text-slate-200">{selected.environment_slug}</dd>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3">
                <dt className="text-slate-500">CPU Utilization</dt>
                <dd className="mt-1 text-slate-200">{selected.cpu_util !== null ? `${selected.cpu_util}%` : 'N/A'}</dd>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3">
                <dt className="text-slate-500">Monthly Cost</dt>
                <dd className="mt-1 font-mono text-slate-200">{formatUsd(selected.monthly_cost_usd)}</dd>
              </div>
            </dl>
            <div className="mt-5">
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Tags</h4>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(selected.tags).map(([k, v]) => (
                  <span key={k} className="rounded-md border border-slate-700 bg-navy-950 px-2 py-1 font-mono text-[11px] text-slate-300">
                    {k}: {v}
                  </span>
                ))}
              </div>
            </div>
            <div className="mt-5">
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Metadata</h4>
              <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-navy-950 p-3 font-mono text-[11px] text-cyan-200">
                {JSON.stringify(selected.metadata, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
