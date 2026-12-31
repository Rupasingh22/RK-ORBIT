import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, AlertTriangle, ArrowRight, Cpu, DollarSign, Server } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../lib/api'
import { statusVariant } from '../lib/status'
import { formatRelativeTime, formatUsd } from '../lib/utils'
import type { AlertItem, FinOpsSummary, OverviewSummary } from '../types'
import { Badge, ErrorState, LoadingState, MetricCard, PageHeader } from '../components/ui/Primitives'

const BAR_COLORS = ['#3B82F6', '#06B6D4', '#6366F1', '#10B981', '#F59E0B']

export function OverviewPage() {
  const [overview, setOverview] = useState<OverviewSummary | null>(null)
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [finops, setFinops] = useState<FinOpsSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const [ov, al, fn] = await Promise.all([
        apiRequest<OverviewSummary>('/resources/overview'),
        apiRequest<AlertItem[]>('/monitoring/alerts'),
        apiRequest<FinOpsSummary>('/finops/summary'),
      ])
      setOverview(ov)
      setAlerts(al.slice(0, 5))
      setFinops(fn)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load overview')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([
      apiRequest<OverviewSummary>('/resources/overview'),
      apiRequest<AlertItem[]>('/monitoring/alerts'),
      apiRequest<FinOpsSummary>('/finops/summary'),
    ])
      .then(([ov, al, fn]) => {
        if (!cancelled) {
          setOverview(ov)
          setAlerts(al.slice(0, 5))
          setFinops(fn)
          setError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load overview')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) return <LoadingState label="Loading cloud operations overview…" />
  if (error || !overview) return <ErrorState message={error || 'No data available'} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Cloud Overview"
        subtitle={`Unified infrastructure health, spend & alerts · Last synced ${formatRelativeTime(overview.last_synced_at)}`}
        dataSource={overview.data_source}
        actions={
          <Link to="/assistant" className="btn-primary">
            Ask AI Ops Assistant
            <ArrowRight className="h-4 w-4" />
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total Resources"
          value={overview.total_resources}
          sublabel={`${overview.healthy_resources} healthy · ${overview.degraded_resources} degraded`}
          icon={Server}
          accent="blue"
        />
        <MetricCard
          label="Open Alerts"
          value={overview.open_alerts}
          sublabel={`${overview.critical_alerts} critical severity`}
          icon={AlertTriangle}
          accent={overview.critical_alerts > 0 ? 'rose' : 'amber'}
        />
        <MetricCard
          label="Avg CPU Utilization"
          value={`${overview.avg_cpu_util}%`}
          sublabel="Across instrumented compute & DB"
          icon={Cpu}
          accent="cyan"
        />
        <MetricCard
          label="Est. Monthly Run Rate"
          value={formatUsd(overview.monthly_run_rate_usd)}
          sublabel={finops ? `Potential savings: ${formatUsd(finops.estimated_monthly_savings_usd)}` : undefined}
          icon={DollarSign}
          accent="emerald"
        />
      </div>

      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="panel p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Inventory by Resource Category</h2>
            <span className="text-xs text-slate-400">{overview.total_resources} total assets</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.by_type}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="type" stroke="#94A3B8" tick={{ fontSize: 12 }} />
                <YAxis stroke="#94A3B8" tick={{ fontSize: 12 }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0B1222', borderColor: '#334155', borderRadius: 8, color: '#E2E8F0' }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {overview.by_type.map((_, i) => (
                    <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Regional Distribution</h2>
            <Activity className="h-4 w-4 text-cyan-400" />
          </div>
          <div className="space-y-3">
            {overview.by_region.map((reg) => {
              const pct = overview.total_resources ? Math.round((reg.count / overview.total_resources) * 100) : 0
              return (
                <div key={reg.region}>
                  <div className="mb-1 flex items-center justify-between text-xs">
                    <span className="font-mono text-slate-200">{reg.region}</span>
                    <span className="text-slate-400">
                      {reg.count} ({pct}%)
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-navy-950">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
          <div className="mt-6 rounded-lg border border-slate-800 bg-navy-950/60 p-3 text-xs text-slate-400">
            <p className="font-medium text-slate-200">Quick Actions</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Link to="/resources" className="text-cyan-400 hover:underline">
                Explore inventory →
              </Link>
              <Link to="/map" className="text-cyan-400 hover:underline">
                View topology →
              </Link>
              <Link to="/approvals" className="text-cyan-400 hover:underline">
                Pending plans →
              </Link>
            </div>
          </div>
        </div>
      </div>

      <div className="panel mt-5 p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Recent Operational Alerts</h2>
          <Link to="/monitoring" className="text-xs font-medium text-cyan-400 hover:underline">
            View all alerts →
          </Link>
        </div>
        {alerts.length === 0 ? (
          <p className="text-sm text-slate-400">No active alerts reported.</p>
        ) : (
          <div className="divide-y divide-slate-800/80">
            {alerts.map((a) => (
              <div key={a.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={statusVariant(a.severity)}>{a.severity}</Badge>
                    <p className="text-sm font-medium text-slate-100">{a.title}</p>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">{a.description}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
