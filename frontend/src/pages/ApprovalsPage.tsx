import React, { useEffect, useState } from 'react'
import { Check, PlayCircle, Plus, ShieldCheck, X } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { useAuth } from '../lib/auth-context'
import { statusVariant } from '../lib/status'
import { formatRelativeTime } from '../lib/utils'
import type { ChangePlan } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

export function ApprovalsPage() {
  const { hasPermission } = useAuth()
  const [plans, setPlans] = useState<ChangePlan[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({
    title: '',
    target_resource_name: '',
    environment_slug: 'staging',
    action_type: 'resize_instance',
    rollback_notes: '',
    impact_preview: '',
  })

  const load = async () => {
    setLoading(true)
    try {
      setPlans(await apiRequest<ChangePlan[]>('/approvals/plans'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load change plans')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    apiRequest<ChangePlan[]>('/approvals/plans')
      .then((res) => {
        if (!cancelled) setPlans(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load change plans')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const act = async (planId: string, action: 'approve' | 'reject' | 'dry-run') => {
    setFeedback(null)
    try {
      await apiRequest(`/approvals/plans/${planId}/${action}`, {
        method: 'POST',
        body: action === 'dry-run' ? undefined : JSON.stringify({ comment: `Action '${action}' from Approval Center` }),
      })
      setFeedback(`Plan ${action} completed successfully.`)
      await load()
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : `Failed to ${action} plan`)
    }
  }

  const createPlan = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiRequest('/approvals/plans', {
        method: 'POST',
        body: JSON.stringify(form),
      })
      setShowCreate(false)
      setForm({
        title: '',
        target_resource_name: '',
        environment_slug: 'staging',
        action_type: 'resize_instance',
        rollback_notes: '',
        impact_preview: '',
      })
      await load()
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Failed to create plan')
    }
  }

  if (loading) return <LoadingState label="Loading approval queue…" />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Approval & Action Center"
        subtitle="Controlled change plans with mandatory human review, expiry enforcement & dry-run sandbox"
        actions={
          <>
            <Badge variant="success">
              <ShieldCheck className="h-3 w-3" /> Prod Writes Disabled
            </Badge>
            {hasPermission('changes:propose') && (
              <button onClick={() => setShowCreate(true)} className="btn-primary">
                <Plus className="h-4 w-4" />
                Propose Change Plan
              </button>
            )}
          </>
        }
      />

      {feedback && (
        <div className="mb-4 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {feedback}
        </div>
      )}

      <div className="space-y-4">
        {plans.map((p) => (
          <div key={p.id} className="panel p-5">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={statusVariant(p.status)}>{p.status.replace(/_/g, ' ')}</Badge>
                  <Badge variant={statusVariant(p.risk_level)}>{p.risk_level} risk</Badge>
                  {p.source === 'ai_draft' && <Badge variant="purple">AI Draft</Badge>}
                  <Badge variant="default">{p.environment_slug}</Badge>
                </div>
                <h3 className="text-base font-semibold text-white">{p.title}</h3>
                <p className="text-xs text-slate-300">{p.description}</p>
                <p className="text-xs text-slate-400">
                  Target: <span className="font-mono text-cyan-300">{p.target_resource_name}</span> · Action:{' '}
                  <span className="font-mono text-slate-200">{p.action_type}</span> · Requested by: {p.requested_by} ·{' '}
                  {formatRelativeTime(p.created_at)}
                </p>
                <p className="text-xs text-slate-400">
                  <span className="font-medium text-slate-300">Rollback:</span> {p.rollback_notes}
                </p>
              </div>

              <div className="flex shrink-0 flex-wrap gap-2">
                {p.status === 'pending' && hasPermission('changes:approve') && (
                  <>
                    <button onClick={() => act(p.id, 'approve')} className="btn-primary text-xs">
                      <Check className="h-3.5 w-3.5" /> Approve
                    </button>
                    <button onClick={() => act(p.id, 'reject')} className="btn-danger text-xs">
                      <X className="h-3.5 w-3.5" /> Reject
                    </button>
                  </>
                )}
                {p.status === 'approved' && hasPermission('changes:execute_dryrun') && (
                  <button onClick={() => act(p.id, 'dry-run')} className="btn-primary text-xs">
                    <PlayCircle className="h-3.5 w-3.5" /> Run Dry-Run Sandbox
                  </button>
                )}
              </div>
            </div>

            {p.dry_run_result && (
              <pre className="mt-4 overflow-x-auto rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-3 font-mono text-[11px] text-emerald-200">
                {JSON.stringify(p.dry_run_result, null, 2)}
              </pre>
            )}
          </div>
        ))}
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <form onSubmit={createPlan} className="panel w-full max-w-lg space-y-4 p-6">
            <h2 className="text-base font-semibold text-white">Propose New Change Plan</h2>
            <input
              className="input-field"
              placeholder="Title (e.g. Rightsize staging worker)"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              required
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                className="input-field"
                placeholder="Target resource name"
                value={form.target_resource_name}
                onChange={(e) => setForm({ ...form, target_resource_name: e.target.value })}
                required
              />
              <select
                className="input-field"
                value={form.environment_slug}
                onChange={(e) => setForm({ ...form, environment_slug: e.target.value })}
              >
                <option value="dev">dev</option>
                <option value="staging">staging</option>
                <option value="prod">prod (dry-run only)</option>
              </select>
            </div>
            <textarea
              className="input-field h-20"
              placeholder="Rollback notes (minimum 10 characters)"
              value={form.rollback_notes}
              onChange={(e) => setForm({ ...form, rollback_notes: e.target.value })}
              minLength={10}
              required
            />
            <textarea
              className="input-field h-16"
              placeholder="Impact preview"
              value={form.impact_preview}
              onChange={(e) => setForm({ ...form, impact_preview: e.target.value })}
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" className="btn-primary">
                Submit for Approval
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
