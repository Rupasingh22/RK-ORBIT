import React from 'react'
import { AlertTriangle, Database, Loader2 } from 'lucide-react'
import { cn } from '../../lib/utils'

export function Badge({
  children,
  variant = 'default',
  className,
}: {
  children: React.ReactNode
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'cyan' | 'purple'
  className?: string
}) {
  const styles: Record<string, string> = {
    default: 'bg-slate-800 text-slate-300 border-slate-700',
    success: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    warning: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    danger: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    info: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
    cyan: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    purple: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  }
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wide',
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  )
}

export function DataSourceTag({ source }: { source?: string }) {
  const isSynthetic = !source || source === 'synthetic'
  return (
    <Badge variant={isSynthetic ? 'cyan' : 'success'}>
      <Database className="h-3 w-3" />
      {isSynthetic ? 'Synthetic Data' : `Live: ${source}`}
    </Badge>
  )
}

export function MetricCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accent = 'blue',
}: {
  label: string
  value: string | number
  sublabel?: string
  icon: React.ElementType
  accent?: 'blue' | 'cyan' | 'emerald' | 'amber' | 'rose'
}) {
  const colors: Record<string, string> = {
    blue: 'from-blue-500/20 to-blue-600/5 text-blue-400 border-blue-500/20',
    cyan: 'from-cyan-500/20 to-cyan-600/5 text-cyan-400 border-cyan-500/20',
    emerald: 'from-emerald-500/20 to-emerald-600/5 text-emerald-400 border-emerald-500/20',
    amber: 'from-amber-500/20 to-amber-600/5 text-amber-400 border-amber-500/20',
    rose: 'from-rose-500/20 to-rose-600/5 text-rose-400 border-rose-500/20',
  }
  return (
    <div className="panel flex items-start justify-between p-4 transition hover:border-slate-700">
      <div className="min-w-0">
        <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
        <p className="mt-1.5 text-2xl font-bold tracking-tight text-white">{value}</p>
        {sublabel && <p className="mt-1 text-xs text-slate-400">{sublabel}</p>}
      </div>
      <div className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border bg-gradient-to-br', colors[accent])}>
        <Icon className="h-5 w-5" />
      </div>
    </div>
  )
}

export function PageHeader({
  title,
  subtitle,
  dataSource,
  actions,
}: {
  title: string
  subtitle: string
  dataSource?: string
  actions?: React.ReactNode
}) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">{title}</h1>
          {dataSource && <DataSourceTag source={dataSource} />}
        </div>
        <p className="mt-1 text-sm text-slate-400">{subtitle}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function LoadingState({ label = 'Loading data…' }: { label?: string }) {
  return (
    <div className="panel flex flex-col items-center justify-center gap-3 p-12 text-slate-400">
      <Loader2 className="h-6 w-6 animate-spin text-cyan-400" />
      <p className="text-sm">{label}</p>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="panel flex flex-col items-center justify-center gap-3 border-rose-500/30 p-10 text-center">
      <AlertTriangle className="h-7 w-7 text-rose-400" />
      <p className="text-sm font-medium text-rose-200">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="btn-secondary mt-1">
          Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="panel flex flex-col items-center justify-center gap-1.5 p-10 text-center">
      <p className="text-sm font-medium text-slate-200">{title}</p>
      <p className="text-xs text-slate-400">{description}</p>
    </div>
  )
}
