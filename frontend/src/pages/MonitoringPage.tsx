import { useEffect, useState } from 'react'
import { Activity, CheckCircle2, Play } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../lib/api'
import { useAuth } from '../lib/auth-context'
import { statusVariant } from '../lib/status'
import { formatRelativeTime } from '../lib/utils'
import type { AlertItem, AlertRule, MetricSeriesResponse } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

export function MonitoringPage() {
  const { hasPermission } = useAuth()
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [rules, setRules] = useState<AlertRule[]>([])
  const [metrics, setMetrics] = useState<MetricSeriesResponse | null>(null)
  const [worker, setWorker] = useState<Record<string, unknown> | null>(null)
  const [metricName, setMetricName] = useState('cpu_percent')
  const [collecting, setCollecting] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const [al, ru, mt, wk] = await Promise.all([
        apiRequest<AlertItem[]>('/monitoring/alerts'),
        apiRequest<AlertRule[]>('/monitoring/rules'),
        apiRequest<MetricSeriesResponse>(`/monitoring/metrics?metric_name=${metricName}&limit=40`),
        apiRequest<Record<string, unknown>>('/monitoring/worker-status'),
      ])
      setAlerts(al)
      setRules(ru)
      setMetrics(mt)
      setWorker(wk)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load monitoring data')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([
      apiRequest<AlertItem[]>('/monitoring/alerts'),
      apiRequest<AlertRule[]>('/monitoring/rules'),
      apiRequest<MetricSeriesResponse>(`/monitoring/metrics?metric_name=${metricName}&limit=40`),
      apiRequest<Record<string, unknown>>('/monitoring/worker-status'),
    ])
      .then(([al, ru, mt, wk]) => {
        if (!cancelled) {
          setAlerts(al)
          setRules(ru)
          setMetrics(mt)
          setWorker(wk)
          setError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load monitoring data')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [metricName])

  const triggerCollect = async () => {
    setCollecting(true)
    try {
      await apiRequest('/monitoring/collect', { method: 'POST' })
      await load()
    } finally {
      setCollecting(false)
    }
  }

  const updateAlert = async (id: string, action: 'acknowledge' | 'resolve') => {
    await apiRequest(`/monitoring/alerts/${id}/${action}`, { method: 'POST' })
    await load()
  }

  if (loading) return <LoadingState label="Loading monitoring telemetry…" />
  if (error) return <ErrorState message={error} onRetry={load} />

  // Aggregate points sharing the same formatted minute bucket to prevent duplicate X-axis ticks
  const bucketMap = new Map<string, { label: string; sortKey: number; sum: number; count: number }>()
  for (const p of metrics?.points || []) {
    const dt = new Date(p.timestamp)
    const minuteKey = `${dt.getFullYear()}-${dt.getMonth()}-${dt.getDate()}-${dt.getHours()}-${dt.getMinutes()}`
    const existing = bucketMap.get(minuteKey)
    if (existing) {
      existing.sum += p.value
      existing.count += 1
    } else {
      bucketMap.set(minuteKey, {
        label: dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        sortKey: dt.getTime(),
        sum: p.value,
        count: 1,
      })
    }
  }
  const chartData = Array.from(bucketMap.values())
    .sort((a, b) => a.sortKey - b.sortKey)
    .map((b) => ({
      time: b.label,
      value: Math.round((b.sum / b.count) * 100) / 100,
      samples: b.count,
    }))

  return (
    <div>
      <PageHeader
        title="Monitoring & Alerts"
        subtitle={`Worker status: ${String(worker?.status || 'ready')} · Last collection: ${formatRelativeTime(worker?.last_collection_at as string | null)}`}
        dataSource={metrics?.data_source}
        actions={
          <>
            <select
              id="monitoring-metric-select"
              name="metric_name"
              aria-label="Select monitoring metric"
              className="input-field w-48"
              value={metricName}
              onChange={(e) => setMetricName(e.target.value)}
            >
              <option value="cpu_percent">CPU Utilization (%)</option>
              <option value="memory_percent">Memory Utilization (%)</option>
              <option value="availability_percent">Availability (%)</option>
            </select>
            {hasPermission('alerts:manage') && (
              <button onClick={triggerCollect} disabled={collecting} className="btn-primary">
                <Play className="h-4 w-4" />
                {collecting ? 'Collecting…' : 'Collect Sample'}
              </button>
            )}
          </>
        }
      />

      <div className="panel mb-5 p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-semibold text-white">
              {metricName.replace('_', ' ').toUpperCase()} ({metrics?.unit || '%'})
            </h2>
          </div>
          <span className="text-xs text-slate-400">{chartData.length} samples</span>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="time" stroke="#94A3B8" tick={{ fontSize: 11 }} />
              <YAxis stroke="#94A3B8" tick={{ fontSize: 11 }} domain={[0, 100]} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0B1222', borderColor: '#334155', borderRadius: 8, color: '#E2E8F0' }}
              />
              <Line type="monotone" dataKey="value" stroke="#06B6D4" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="panel p-5 lg:col-span-2">
          <h2 className="mb-4 text-sm font-semibold text-white">Active & Historical Alerts ({alerts.length})</h2>
          <div className="space-y-3">
            {alerts.map((a) => (
              <div key={a.id} className="rounded-lg border border-slate-800 bg-navy-950/70 p-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={statusVariant(a.severity)}>{a.severity}</Badge>
                      <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
                      <span className="text-sm font-medium text-white">{a.title}</span>
                    </div>
                    <p className="mt-1.5 text-xs text-slate-400">{a.description}</p>
                    {a.assigned_to && <p className="mt-1 text-[11px] text-cyan-400">Assigned: {a.assigned_to}</p>}
                  </div>
                  {hasPermission('alerts:manage') && a.status !== 'resolved' && (
                    <div className="flex shrink-0 gap-2">
                      {a.status === 'open' && (
                        <button onClick={() => updateAlert(a.id, 'acknowledge')} className="btn-secondary text-xs">
                          Acknowledge
                        </button>
                      )}
                      <button onClick={() => updateAlert(a.id, 'resolve')} className="btn-primary text-xs">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Resolve
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Configured Alert Rules</h2>
          <div className="space-y-3">
            {rules.map((r) => (
              <div key={r.id} className="rounded-lg border border-slate-800 bg-navy-950/70 p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-medium text-slate-100">{r.name}</p>
                  <Badge variant={statusVariant(r.severity)}>{r.severity}</Badge>
                </div>
                <p className="mt-1 font-mono text-slate-400">
                  {r.metric_name} {r.operator} {r.threshold}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
