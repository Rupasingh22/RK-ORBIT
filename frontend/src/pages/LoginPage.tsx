import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Lock, Orbit, ShieldCheck } from 'lucide-react'
import { useAuth } from '../lib/auth-context'

export function LoginPage() {
  const { login, register } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [role, setRole] = useState('admin')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(email, password)
      } else {
        await register({ email, password, full_name: fullName, role })
      }
      navigate('/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-obsidian px-4 py-10">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-2xl border border-slate-800/80 bg-navy-900 shadow-2xl md:grid-cols-2">
        <div className="hidden flex-col justify-between bg-gradient-to-br from-navy-950 via-navy-900 to-blue-950/60 p-8 md:flex">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-cyan-400 shadow-glow">
                <Orbit className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-wider text-white">RK-ORBIT</h1>
                <p className="text-[11px] uppercase tracking-widest text-cyan-400">Intelligent Cloud Ops</p>
              </div>
            </div>
            <h2 className="mt-10 text-2xl font-semibold leading-snug text-white">
              Unified Cloud Inventory, FinOps, AI Operations & Approval Governance.
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-slate-400">
              Enterprise-grade observability and change control with strict read-only safety defaults,
              source-grounded AI diagnostics, and tenant-isolated PostgreSQL persistence.
            </p>
          </div>

          <div className="space-y-3 rounded-xl border border-slate-800/80 bg-navy-950/70 p-4 text-xs text-slate-300">
            <div className="flex items-center gap-2 text-cyan-300">
              <ShieldCheck className="h-4 w-4" />
              <span className="font-medium">Security Defaults Active</span>
            </div>
            <p>• Production writes disabled by default (`dry-run` only)</p>
            <p>• Synthetic provider adapter requires zero paid credentials</p>
            <p>• Role-based access control across 5 operational roles</p>
          </div>
        </div>

        <div className="p-8">
          <div className="mb-6 flex items-center gap-2 md:hidden">
            <Orbit className="h-6 w-6 text-cyan-400" />
            <span className="text-lg font-bold text-white">RK-ORBIT</span>
          </div>

          <div className="mb-6 flex rounded-lg border border-slate-800 bg-navy-950 p-1">
            <button
              type="button"
              onClick={() => {
                setMode('login')
                setError(null)
              }}
              className={`flex-1 rounded-md py-2 text-xs font-medium transition ${
                mode === 'login' ? 'bg-blue-600/20 text-cyan-300 border border-cyan-500/30' : 'text-slate-400 hover:text-white'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register')
                setError(null)
              }}
              className={`flex-1 rounded-md py-2 text-xs font-medium transition ${
                mode === 'register' ? 'bg-blue-600/20 text-cyan-300 border border-cyan-500/30' : 'text-slate-400 hover:text-white'
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label htmlFor="full-name" className="mb-1.5 block text-xs font-medium text-slate-300">Full Name</label>
                  <input
                    id="full-name"
                    name="full_name"
                    autoComplete="name"
                    className="input-field"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Rivera"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="operational-role" className="mb-1.5 block text-xs font-medium text-slate-300">Operational Role</label>
                  <select id="operational-role" name="role" className="input-field" value={role} onChange={(e) => setRole(e.target.value)}>
                    <option value="admin">Admin (full access)</option>
                    <option value="cloud_engineer">Cloud Engineer</option>
                    <option value="sre">SRE (monitoring & approvals)</option>
                    <option value="finops">FinOps Analyst</option>
                    <option value="viewer">Viewer (read-only)</option>
                  </select>
                </div>
              </>
            )}

            <div>
              <label htmlFor="email-address" className="mb-1.5 block text-xs font-medium text-slate-300">Email Address</label>
              <input
                id="email-address"
                name="email"
                type="email"
                autoComplete="email"
                className="input-field"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="operator@company.com"
                required
              />
            </div>

            <div>
              <label htmlFor="password-input" className="mb-1.5 block text-xs font-medium text-slate-300">Password</label>
              <input
                id="password-input"
                name="password"
                type="password"
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                className="input-field"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                minLength={mode === 'register' ? 8 : 1}
                required
              />
            </div>

            {error && (
              <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                {error}
              </div>
            )}

            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              <Lock className="h-4 w-4" />
              {submitting ? 'Authenticating…' : mode === 'login' ? 'Sign In to RK-ORBIT' : 'Create Workspace Account'}
            </button>
          </form>

          <p className="mt-5 text-center text-[11px] text-slate-500">
            First time here? Register an account above to automatically join the demo synthetic workspace.
          </p>
        </div>
      </div>
    </div>
  )
}
