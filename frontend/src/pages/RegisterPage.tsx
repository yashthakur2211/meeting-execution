import { useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { useAuthStore } from '@/store/authStore'
import { useAuth } from '@/hooks/useAuth'
import { queryClient } from '@/lib/queryClient'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'

interface FormData {
  name:            string
  email:           string
  password:        string
  confirmPassword: string
}

function getErrorMessage(error: unknown): string {
  const e = error as { response?: { data?: { detail?: string; error?: string } } }
  return e?.response?.data?.detail || e?.response?.data?.error || 'Registration failed. Please try again.'
}

export function RegisterPage() {
  const { register: registerUser, isRegistering, registerError } = useAuth()
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated())
  const storeLogout = useAuthStore((s) => s.logout)
  const navigate = useNavigate()

  // Clear any existing session on mount so a different account can register cleanly.
  useEffect(() => {
    storeLogout()
    queryClient.clear()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Redirect after successful registration (isAuthenticated flips false → true)
  useEffect(() => {
    if (isAuthenticated) navigate('/dashboard', { replace: true })
  }, [isAuthenticated, navigate])

  const { register, handleSubmit, watch, formState: { errors } } = useForm<FormData>()

  const onSubmit = ({ name, email, password }: FormData) => {
    registerUser({ name, email, password })
  }

  return (
    <div className="flex min-h-screen">
      {/* ── Left branding panel ─────────────────────────────────────────── */}
      <div className="hidden lg:flex lg:w-5/12 flex-col justify-between bg-slate-900 p-12">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500">
            <BoltIcon className="h-4 w-4 text-white" />
          </div>
          <span className="text-base font-semibold text-white">MeetExec</span>
        </div>

        <div>
          <h2 className="text-3xl font-bold text-white leading-snug">
            Start executing on<br />your meetings today.
          </h2>
          <p className="mt-4 text-base text-slate-400 leading-relaxed">
            Join teams that never let a meeting action item fall through the cracks again.
          </p>

          <div className="mt-10 space-y-5">
            {[
              { step: '01', label: 'Upload your recording', desc: 'MP3, MP4, WAV, WEBM up to 500 MB' },
              { step: '02', label: 'AI extracts tasks',     desc: 'GPT-4o identifies action items & owners' },
              { step: '03', label: 'Emails go out',         desc: 'Each assignee gets a personalised task link' },
            ].map(({ step, label, desc }) => (
              <div key={step} className="flex items-start gap-4">
                <span className="mt-0.5 text-xs font-bold text-slate-600">{step}</span>
                <div>
                  <p className="text-sm font-medium text-slate-200">{label}</p>
                  <p className="text-xs text-slate-500">{desc}</p>
                </div>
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
            <h1 className="text-2xl font-bold text-slate-900">Create your account</h1>
            <p className="mt-1.5 text-sm text-slate-500">Free to get started — no credit card required</p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <Input
              label="Full name"
              type="text"
              autoComplete="name"
              placeholder="Jane Smith"
              error={errors.name?.message}
              {...register('name', {
                required: 'Name is required',
                minLength: { value: 2, message: 'Name must be at least 2 characters' },
              })}
            />

            <Input
              label="Work email"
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
              autoComplete="new-password"
              placeholder="Min. 8 characters"
              error={errors.password?.message}
              {...register('password', {
                required: 'Password is required',
                minLength: { value: 8, message: 'Must be at least 8 characters' },
              })}
            />

            <Input
              label="Confirm password"
              type="password"
              autoComplete="new-password"
              placeholder="••••••••"
              error={errors.confirmPassword?.message}
              {...register('confirmPassword', {
                required: 'Please confirm your password',
                validate: (v) => v === watch('password') || 'Passwords do not match',
              })}
            />

            {registerError && (
              <div className="rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700">
                {getErrorMessage(registerError)}
              </div>
            )}

            <Button type="submit" className="w-full" size="lg" loading={isRegistering}>
              Create account
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-500">
            Already have an account?{' '}
            <Link to="/login" className="font-medium text-brand-600 hover:text-brand-700 hover:underline">
              Sign in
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
