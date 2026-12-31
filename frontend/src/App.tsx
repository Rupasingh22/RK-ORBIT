import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './lib/auth'
import { useAuth } from './lib/auth-context'
import { AppLayout } from './components/layout/AppLayout'
import { LoadingState } from './components/ui/Primitives'
import { LoginPage } from './pages/LoginPage'
import { OverviewPage } from './pages/OverviewPage'
import { ResourcesPage } from './pages/ResourcesPage'
import { InfraMapPage } from './pages/InfraMapPage'
import { MonitoringPage } from './pages/MonitoringPage'
import { FinOpsPage } from './pages/FinOpsPage'
import { DeploymentsPage } from './pages/DeploymentsPage'
import { TemplatesPage } from './pages/TemplatesPage'
import { AssistantPage } from './pages/AssistantPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { AdminAuditPage } from './pages/AdminAuditPage'
import { SettingsPage } from './pages/SettingsPage'

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-obsidian p-6">
        <LoadingState label="Restoring session…" />
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <AppLayout />
              </RequireAuth>
            }
          >
            <Route index element={<OverviewPage />} />
            <Route path="resources" element={<ResourcesPage />} />
            <Route path="map" element={<InfraMapPage />} />
            <Route path="monitoring" element={<MonitoringPage />} />
            <Route path="finops" element={<FinOpsPage />} />
            <Route path="deployments" element={<DeploymentsPage />} />
            <Route path="templates" element={<TemplatesPage />} />
            <Route path="assistant" element={<AssistantPage />} />
            <Route path="approvals" element={<ApprovalsPage />} />
            <Route path="admin" element={<AdminAuditPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
