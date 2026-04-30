import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { queryClient } from '@/lib/queryClient'
import { ProtectedRoute } from '@/components/ProtectedRoute'
import { Layout } from '@/components/Layout'
import { SubscriptionProvider } from '@/context/SubscriptionContext'
import { UpgradeModal } from '@/components/UpgradeModal'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { RegisterPage } from '@/pages/RegisterPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { MeetingsPage } from '@/pages/MeetingsPage'
import { NewMeetingPage } from '@/pages/NewMeetingPage'
import { MeetingDetailPage } from '@/pages/MeetingDetailPage'
import { TaskUpdatePage } from '@/pages/TaskUpdatePage'
import { VerifyEmailPage } from '@/pages/VerifyEmailPage'
<<<<<<< HEAD
import { CalendarPage } from '@/pages/CalendarPage'
import { BillingPage } from '@/pages/BillingPage'
=======
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          {/* ── Public marketing routes ───────────────────────────────────── */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Public token-gated task update page (no login required) */}
          <Route path="/tasks/update" element={<TaskUpdatePage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />

          {/* ── Protected routes (require login) ──────────────────────────── */}
          <Route element={<ProtectedRoute />}>
            <Route element={
              <SubscriptionProvider>
                <UpgradeModal />
                <Layout />
              </SubscriptionProvider>
            }>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/meetings" element={<MeetingsPage />} />
              <Route path="/meetings/new" element={<NewMeetingPage />} />
              <Route path="/meetings/:id" element={<MeetingDetailPage />} />
<<<<<<< HEAD
              <Route path="/calendar" element={<CalendarPage />} />
              <Route path="/settings/billing" element={<BillingPage />} />
=======
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6

              {/* Catch-all inside protected area */}
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>

      {import.meta.env.DEV && <ReactQueryDevtools initialIsOpen={false} />}
    </QueryClientProvider>
  )
}
