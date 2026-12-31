import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import {
  Activity,
  Bot,
  CheckSquare,
  DollarSign,
  FileCode2,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Network,
  Orbit,
  Server,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react'
import { useAuth } from '../../lib/auth-context'
import { cn } from '../../lib/utils'
import { Badge } from '../ui/Primitives'

const NAV_ITEMS = [
  { to: '/', label: 'Cloud Overview', icon: LayoutDashboard, end: true },
  { to: '/resources', label: 'Resource Explorer', icon: Server },
  { to: '/map', label: 'Infrastructure Map', icon: Network },
  { to: '/monitoring', label: 'Monitoring & Alerts', icon: Activity },
  { to: '/finops', label: 'Cost & FinOps', icon: DollarSign },
  { to: '/deployments', label: 'Deployments', icon: GitBranch },
  { to: '/templates', label: 'Infra Templates', icon: FileCode2 },
  { to: '/assistant', label: 'AI Ops Assistant', icon: Bot },
  { to: '/approvals', label: 'Approval Center', icon: CheckSquare },
  { to: '/admin', label: 'Admin & Audit', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function AppLayout() {
  const { user, logout } = useAuth()
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center gap-3 border-b border-slate-800/80 px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-cyan-400 shadow-glow">
          <Orbit className="h-5 w-5 text-white" />
        </div>
        <div>
          <p className="text-sm font-bold tracking-wider text-white">RK-ORBIT</p>
          <p className="text-[10px] font-medium uppercase tracking-widest text-cyan-400">Cloud Ops Platform</p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition',
                isActive
                  ? 'border border-cyan-500/30 bg-gradient-to-r from-blue-600/20 to-cyan-500/10 text-cyan-300'
                  : 'border border-transparent text-slate-400 hover:bg-navy-800/80 hover:text-slate-100'
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800/80 p-3">
        <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3">
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-xs font-medium text-slate-200">{user?.full_name}</p>
            <Badge variant="info">{user?.role?.replace('_', ' ')}</Badge>
          </div>
          <p className="mt-0.5 truncate text-[11px] text-slate-500">{user?.email}</p>
          <button
            onClick={() => logout()}
            className="mt-2.5 flex w-full items-center justify-center gap-2 rounded-md border border-slate-700/80 bg-navy-900 py-1.5 text-xs font-medium text-slate-300 transition hover:border-rose-500/40 hover:text-rose-300"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen bg-obsidian text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800/80 bg-navy-950/95 lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile sidebar drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setSidebarOpen(false)} />
          <aside className="relative z-10 w-64 border-r border-slate-800 bg-navy-950">
            <button
              aria-label="Close navigation"
              onClick={() => setSidebarOpen(false)}
              className="absolute right-3 top-4 rounded-md p-1 text-slate-400 hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-800/80 bg-navy-950/90 px-4 backdrop-blur lg:px-6">
          <div className="flex items-center gap-3">
            <button
              aria-label="Open navigation"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg border border-slate-800 bg-navy-900 p-2 text-slate-300 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="hidden items-center gap-2 sm:flex">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              <span className="text-xs font-medium text-slate-300">Read-Only Safety Mode</span>
              <span className="text-slate-700">•</span>
              <span className="text-xs text-slate-400">Production Writes Disabled</span>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <Badge variant="cyan">Synthetic Demo Adapter</Badge>
            <Badge variant="info" className="hidden sm:inline-flex">
              API Connected
            </Badge>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 lg:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
