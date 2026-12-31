import { useEffect, useState } from 'react'
import { CheckCircle2, FileCode2, ShieldAlert } from 'lucide-react'
import { apiRequest } from '../lib/api'
import type { InfraTemplate } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

export function TemplatesPage() {
  const [items, setItems] = useState<InfraTemplate[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [draftJson, setDraftJson] = useState('{\n  "version": "1.0.0",\n  "resources": {\n    "bucket": { "encryption": "SSE-KMS" }\n  }\n}')
  const [validation, setValidation] = useState<{ is_valid: boolean; errors: string[] } | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      setItems(await apiRequest<InfraTemplate[]>('/templates'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load templates')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    apiRequest<InfraTemplate[]>('/templates')
      .then((res) => {
        if (!cancelled) {
          setItems(res)
          setError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load templates')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const runValidate = async () => {
    try {
      const parsed = JSON.parse(draftJson)
      const res = await apiRequest<{ is_valid: boolean; errors: string[] }>('/templates/validate', {
        method: 'POST',
        body: JSON.stringify(parsed),
      })
      setValidation(res)
    } catch (err) {
      setValidation({ is_valid: false, errors: [err instanceof Error ? err.message : 'Invalid JSON'] })
    }
  }

  if (loading) return <LoadingState label="Loading infrastructure templates…" />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div>
      <PageHeader
        title="Infrastructure Templates"
        subtitle="Reusable blueprints with automatic secret-leak validation"
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="space-y-4">
          {items.map((tpl) => (
            <div key={tpl.id} className="panel p-5">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <FileCode2 className="h-4 w-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">{tpl.name}</h3>
                </div>
                <Badge variant={tpl.is_valid ? 'success' : 'danger'}>
                  {tpl.is_valid ? 'Validated' : 'Invalid'}
                </Badge>
              </div>
              <p className="mt-1.5 text-xs text-slate-400">{tpl.description}</p>
              <div className="mt-2 flex gap-2">
                <Badge variant="info">{tpl.category}</Badge>
                <Badge variant="default">v{tpl.version}</Badge>
              </div>
              <pre className="mt-3 overflow-x-auto rounded-lg border border-slate-800 bg-navy-950 p-3 font-mono text-[11px] text-cyan-200">
                {JSON.stringify(tpl.template_body, null, 2)}
              </pre>
            </div>
          ))}
        </div>

        <div className="panel h-fit p-5">
          <h2 className="text-sm font-semibold text-white">Live Template & Secret Validator</h2>
          <p className="mt-1 text-xs text-slate-400">
            Paste JSON below to validate structure and verify zero embedded credentials or private keys.
          </p>
          <textarea
            className="input-field mt-3 h-64 font-mono text-xs"
            value={draftJson}
            onChange={(e) => setDraftJson(e.target.value)}
          />
          <button onClick={runValidate} className="btn-primary mt-3">
            Validate Template
          </button>
          {validation && (
            <div
              className={`mt-3 rounded-lg border p-3 text-xs ${
                validation.is_valid
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-200'
              }`}
            >
              <div className="flex items-center gap-2 font-medium">
                {validation.is_valid ? <CheckCircle2 className="h-4 w-4" /> : <ShieldAlert className="h-4 w-4" />}
                {validation.is_valid ? 'Template passed structure & secret scan.' : 'Validation issues found:'}
              </div>
              {validation.errors.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {validation.errors.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
