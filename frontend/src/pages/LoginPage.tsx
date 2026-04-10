import { useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { useAuthStore } from '@/store/authStore'
import { useAuth } from '@/hooks/useAuth'
import { queryClient } from '@/lib/queryClient'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'

interface FormData {
  email:    string
  password: string
}

function getErrorMessage(error: unknown): string {
  const e = error as { response?: { data?: { detail?: string; error?: string } } }
  return e?.response?.data?.detail || e?.response?.data?.error || 'Login failed. Please check your credentials.'
}

export function LoginPage() {
  const { login, isLoggingIn, loginError } = useAuth()
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated())
  const storeLogout = useAuthStore((s) => s.logout)
  const navigate  = useNavigate()
  const location  = useLocation()
  const from = (location.state as { from?: { pathname: string } })?.from?.pathname ?? '/dashboard'

  // Clear any existing session on mount so a different account can log in cleanly.
  // Without this, a logged-in user navigating to /login is silently redirected and
  // sees the previous account's data — a security issue.
  useEffect(() => {
    storeLogout()
    queryClient.clear()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Redirect after a successful login (isAuthenticated flips false → true)
  useEffect(() => {
    if (isAuthenticated) navigate(from, { replace: true })
  }, [isAuthenticated, navigate, from])

  const { register, handleSubmit, formState: { errors } } = useForm<FormData>()

  return (
    <div className="flex min-h-screen">
      {/* ── Left branding panel ─────────────────────────────────────────── */}
      <div className="hidden lg:flex lg:w-5/12 flex-col justify-between bg-slate-900 p-12">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500">
            <BoltIcon className="h-4.5 w-4.5 text-white" />
          </div>
          <span className="text-base font-semibold text-white">MeetExec</span>
        </div>

        <div>
          <h2 className="text-3xl font-bold text-white leading-snug">
            Turn meetings into<br />executed action.
          </h2>
          <p className="mt-4 text-base text-slate-400 leading-relaxed">
            AI-powered transcription, task extraction, and automatic follow-up — so nothing slips through the cracks.
          </p>

          <div className="mt-10 space-y-4">
            {[
              { icon: '🎙️', text: 'Transcribe recordings with speaker diarization' },
              { icon: '✅', text: 'Extract action items automatically with GPT-4o' },
              { icon: '📧', text: 'Send personalised task emails to each assignee' },
            ].map(({ icon, text }) => (
              <div key={text} className="flex items-center gap-3">
                <span className="text-lg">{icon}</span>
                <span className="text-sm text-slate-300">{text}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="text-xs text-slate-600">© 2026 MeetExec. All rights reserved.</p>
      </div>

      {/* ── Right form panel ────────────────────────────────────────────── */}
      <div className="flex flex-1 flex-col items-center justify-center bg-white px-6 py-12">
        <div className="w-full max-w-sm">
          {/* Mobile logo */}
          <div className="mb-8 flex items-center gap-2 lg:hidden">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500">
              <BoltIcon className="h-4 w-4 text-white" />
            </div>
            <span className="text-base font-semibold text-slate-900">MeetExec</span>
          </div>

          <div className="mb-8">
            <h1 className="text-2xl font-bold text-slate-900">Welcome back</h1>
            <p className="mt-1.5 text-sm text-slate-500">Sign in to your account to continue</p>
          </div>

          <form onSubmit={handleSubmit((data) => login(data))} className="space-y-4">
            <Input
              label="Email address"
              type="email"
              autoComplete="email"
              placeholder="you@company.com"
              error={errors.email?.message}
              {...register('email', {
                required: 'Email is required',
                pattern: { value: /^\S+@\S+$/, message: 'Enter a valid email' },
              })}
            />

            <Input
              label="Password"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              error={errors.password?.message}
              {...register('password', { required: 'Password is required' })}
            />

            {loginError && (
              <div className="rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700">
                {getErrorMessage(loginError)}
              </div>
            )}

            <Button type="submit" className="w-full" size="lg" loading={isLoggingIn}>
              Sign in
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-500">
            Don't have an account?{' '}
            <Link to="/register" className="font-medium text-brand-600 hover:text-brand-700 hover:underline">
              Create one free
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}

function BoltIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M13 3L4 14h7l-1 7 9-11h-7l1-7z" />
    </svg>
  )
}
