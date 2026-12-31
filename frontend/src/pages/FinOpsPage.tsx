import { useEffect, useState } from 'react'
import { AlertCircle, DollarSign, Lightbulb, TrendingDown } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../lib/api'
import { statusVariant } from '../lib/status'
import { formatUsd } from '../lib/utils'
import type { FinOpsSummary } from '../types'
import { Badge, ErrorState, LoadingState, MetricCard, PageHeader } from '../components/ui/Primitives'

export function FinOpsPage() {
  const [data, setData] = useState<FinOpsSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      setData(await apiRequest<FinOpsSummary>('/finops/summary'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load FinOps summary')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    apiRequest<FinOpsSummary>('/finops/summary')
      .then((res) => {
        if (!cancelled) setData(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load FinOps summary')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) return <LoadingState label="Computing FinOps cost analytics…" />
  if (error || !data) return <ErrorState message={error || 'No billing records'} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Cost & FinOps Center"
        subtitle="30-day spend breakdown, anomaly detection, budgets & explainable optimization estimates"
        dataSource={data.data_source}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <MetricCard
          label="30-Day Tracked Spend"
          value={formatUsd(data.total_spend_usd)}
          sublabel="Synthetic billing data (no live invoices)"
          icon={DollarSign}
          accent="blue"
        />
        <MetricCard
          label="Detected Anomalies"
          value={data.anomalies.length}
          sublabel="Deviation above rolling baseline"
          icon={AlertCircle}
          accent={data.anomalies.length > 0 ? 'amber' : 'emerald'}
        />
        <MetricCard
          label="Est. Monthly Savings"
          value={formatUsd(data.estimated_monthly_savings_usd)}
          sublabel={`${data.recommendations.length} explainable recommendations`}
          icon={TrendingDown}
          accent="emerald"
        />
      </div>

      <div className="panel mt-5 p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Daily Spend Trend (USD)</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.daily_trend}>
              <defs>
                <linearGradient id="costGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#06B6D4" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#06B6D4" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="date" stroke="#94A3B8" tick={{ fontSize: 10 }} />
              <YAxis stroke="#94A3B8" tick={{ fontSize: 11 }} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0B1222', borderColor: '#334155', borderRadius: 8, color: '#E2E8F0' }}
              />
              <Area type="monotone" dataKey="amount_usd" stroke="#06B6D4" fill="url(#costGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="panel p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Budgets & Thresholds</h2>
          <div className="space-y-4">
            {data.budgets.map((b) => (
              <div key={b.id}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-200">{b.name}</span>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-slate-400">
                      {formatUsd(b.current_spend_usd)} / {formatUsd(b.monthly_limit_usd)}
                    </span>
                    <Badge variant={statusVariant(b.status)}>{b.utilization_pct}%</Badge>
                  </div>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-navy-950">
                  <div
                    className={`h-full rounded-full ${
                      b.status === 'critical'
                        ? 'bg-rose-500'
                        : b.status === 'warning'
                        ? 'bg-amber-400'
                        : 'bg-emerald-400'
                    }`}
                    style={{ width: `${Math.min(b.utilization_pct, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Spend by Service</h2>
          <div className="space-y-2.5">
            {data.by_service.map((s) => (
              <div key={s.service} className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-950/60 px-3 py-2 text-xs">
                <span className="font-medium text-slate-200">{s.service}</span>
                <span className="font-mono text-cyan-300">{formatUsd(s.amount_usd)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="panel mt-5 p-5">
        <div className="mb-4 flex items-center gap-2">
          <Lightbulb className="h-4 w-4 text-amber-400" />
          <h2 className="text-sm font-semibold text-white">Explainable Optimization Recommendations</h2>
        </div>
        <div className="space-y-3">
          {data.recommendations.map((rec) => (
            <div key={rec.id} className="rounded-lg border border-slate-800 bg-navy-950/70 p-4">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="purple">{rec.category}</Badge>
                    <Badge variant={rec.confidence === 'high' ? 'success' : 'warning'}>{rec.confidence} confidence</Badge>
                    <p className="text-sm font-medium text-white">{rec.title}</p>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-300">{rec.rationale}</p>
                  <p className="mt-1 text-[11px] text-slate-500">Assumptions: {rec.assumptions}</p>
                </div>
                <div className="shrink-0 text-right">
                  <p className="text-lg font-bold text-emerald-400">+{formatUsd(rec.estimated_monthly_savings_usd)}/mo</p>
                  <p className="text-[11px] text-slate-500">estimated</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
