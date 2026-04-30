import { useEffect, useState, useRef } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { motion, AnimatePresence } from 'framer-motion'
import { Zap, Mic, CheckCircle2, Mail, Eye, EyeOff, ArrowRight, Check } from 'lucide-react'
import { useAuthStore, type AuthUser } from '@/store/authStore'
import { useAuth } from '@/hooks/useAuth'
import { authApi } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import {
  signInWithGoogle as firebaseGoogle,
  signInWithApple  as firebaseApple,
} from '@/lib/firebase'

interface FormData {
  email:    string
  password: string
}

const FEATURES_LIST = [
  { icon: Mic,          bg: 'bg-violet-50 border-violet-100',  iconColor: 'text-violet-500',  text: 'Transcribe recordings with speaker diarization' },
  { icon: CheckCircle2, bg: 'bg-emerald-50 border-emerald-100', iconColor: 'text-emerald-500', text: 'Extract action items automatically with GPT-4o'  },
  { icon: Mail,         bg: 'bg-sky-50 border-sky-100',         iconColor: 'text-sky-500',     text: 'Send personalised task emails to each assignee'  },
]

const TESTIMONIALS = [
  { quote: 'MeetExec cut our post-meeting follow-up time from 2 hours to 5 minutes.', name: 'Sarah Chen',   role: 'Head of Product · Acme Corp',      initials: 'SC', gradient: 'from-brand-500 to-cyan-500'   },
  { quote: 'Zero dropped action items since we switched. The AI accuracy is remarkable.', name: 'James Park', role: 'Engineering Manager · Cloudbase',  initials: 'JP', gradient: 'from-cyan-500 to-sky-500'     },
  { quote: "Our weekly standups became 30% shorter because everyone already knows what they own.", name: 'Priya Nair', role: 'VP Ops · TechScale', initials: 'PN', gradient: 'from-sky-500 to-brand-600' },
]

function AnimatedFeatureSteps() {
  const [activeStep, setActiveStep] = useState(0)
  const [progress, setProgress] = useState(0)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const progressRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    const STEP_DURATION = 3000
    const TICK = 50

    const startProgress = () => {
      setProgress(0)
      if (progressRef.current) clearInterval(progressRef.current)
      progressRef.current = setInterval(() => {
        setProgress((p) => Math.min(p + (100 * TICK) / STEP_DURATION, 100))
      }, TICK)
    }

    startProgress()
    intervalRef.current = setInterval(() => {
      setActiveStep((s) => {
        const next = (s + 1) % FEATURES_LIST.length
        startProgress()
        return next
      })
    }, STEP_DURATION)

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
      if (progressRef.current) clearInterval(progressRef.current)
    }
  }, [])

  return (
    <div className="mt-10 space-y-0">
      {FEATURES_LIST.map(({ icon: Icon, bg, iconColor, text }, i) => {
        const isActive    = i === activeStep
        const isCompleted = i < activeStep || (activeStep === 0 && i === FEATURES_LIST.length - 1 && progress > 90)
        const isLast      = i === FEATURES_LIST.length - 1

        return (
          <div key={text} className="flex gap-4">
            {/* Left rail: icon + connector */}
            <div className="flex flex-col items-center">
              <div className={`relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition-all duration-500 ${
                isActive    ? `${bg} ${iconColor} border-current shadow-sm scale-110`
                : isCompleted ? 'bg-brand-50 border-brand-200 text-brand-500'
                : 'bg-slate-50 border-slate-200 text-slate-400'
              }`}>
                {isCompleted && !isActive
                  ? <Check size={15} strokeWidth={3} />
                  : <Icon size={16} />
                }
                {/* Pulse ring when active */}
                {isActive && (
                  <span className="absolute inset-0 rounded-xl animate-ping opacity-20 bg-current" />
                )}
              </div>

              {/* Vertical connector with fill animation */}
              {!isLast && (
                <div className="relative my-1 w-px flex-1 overflow-hidden bg-slate-200" style={{ minHeight: 28 }}>
                  <motion.div
                    className="absolute top-0 w-full bg-brand-400"
                    initial={{ height: '0%' }}
                    animate={{ height: isCompleted ? '100%' : isActive ? `${progress}%` : '0%' }}
                    transition={{ duration: 0.05, ease: 'linear' }}
                  />
                </div>
              )}
            </div>

            {/* Content */}
            <div className={`pb-6 transition-all duration-300 ${isActive ? 'opacity-100' : 'opacity-50'}`}>
              <p className={`text-sm font-semibold transition-colors duration-300 ${isActive ? 'text-tx-primary' : 'text-tx-body'}`}>
                {text}
              </p>
            </div>
          </div>
        )
      })}
    </div>
  )
}

function RotatingTestimonial() {
  const [index, setIndex] = useState(0)

  useEffect(() => {
    const t = setInterval(() => setIndex((i) => (i + 1) % TESTIMONIALS.length), 5000)
    return () => clearInterval(t)
  }, [])

  const t = TESTIMONIALS[index]

  return (
    <div className="mt-10 rounded-2xl border border-app-border bg-app-surface/60 p-5 min-h-[110px] relative overflow-hidden">
      <AnimatePresence mode="wait">
        <motion.div
          key={index}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -12 }}
          transition={{ duration: 0.35, ease: 'easeInOut' }}
        >
          <p className="text-sm italic text-tx-body leading-relaxed">
            "{t.quote}"
          </p>
          <div className="mt-3 flex items-center gap-2.5">
            <div className={`flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br ${t.gradient} text-xs font-bold text-white`}>
              {t.initials}
            </div>
            <div>
              <div className="text-xs font-semibold text-tx-primary">{t.name}</div>
              <div className="text-xs text-tx-muted">{t.role}</div>
            </div>
          </div>
        </motion.div>
      </AnimatePresence>

      {/* Dot indicators */}
      <div className="mt-3 flex gap-1.5">
        {TESTIMONIALS.map((_, i) => (
          <button
            key={i}
            onClick={() => setIndex(i)}
            className={`h-1.5 rounded-full transition-all duration-300 ${i === index ? 'w-4 bg-brand-500' : 'w-1.5 bg-slate-300'}`}
          />
        ))}
      </div>
    </div>
  )
}

function getErrorMessage(error: unknown): string {
  const e = error as { response?: { data?: { detail?: unknown; error?: string } } }
  const detail = e?.response?.data?.detail
  if (detail && typeof detail === 'object' && (detail as Record<string, string>).code === 'EMAIL_NOT_VERIFIED') {
    return '__EMAIL_NOT_VERIFIED__'
  }
  return (typeof detail === 'string' ? detail : null) || e?.response?.data?.error || 'Login failed. Please check your credentials.'
}

function getUnverifiedEmail(error: unknown): string | null {
  const e = error as { response?: { data?: { detail?: unknown } } }
  const detail = e?.response?.data?.detail
  if (detail && typeof detail === 'object') {
    return (detail as Record<string, string>).email ?? null
  }
  return null
}

export function LoginPage() {
  const { login, isLoggingIn, loginError } = useAuth()
  const { isAuthenticated, setAuth, logout: storeLogout } = useAuthStore()
  const navigate  = useNavigate()
  const location  = useLocation()
  const from = (location.state as { from?: { pathname: string } })?.from?.pathname ?? '/dashboard'
  const [showPwd,    setShowPwd]    = useState(false)
  const [socialErr,  setSocialErr]  = useState('')
  const [socialLoad, setSocialLoad] = useState<'google' | 'apple' | null>(null)

  useEffect(() => {
    storeLogout()
    queryClient.clear()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (isAuthenticated()) navigate(from, { replace: true })
  }, [isAuthenticated, navigate, from])

  const { register, handleSubmit, formState: { errors } } = useForm<FormData>()

  // ── Firebase OAuth popup handler ─────────────────────────────────────────
  async function handleSocialLogin(provider: 'google' | 'apple') {
    setSocialErr('')
    setSocialLoad(provider)
    try {
      const credential = provider === 'google' ? await firebaseGoogle() : await firebaseApple()
      const firebaseToken = await credential.user.getIdToken()

      try {
        // Exchange Firebase token for app JWT
        const res = await authApi.socialLogin({ firebase_token: firebaseToken, provider })
        const { access_token, refresh_token, user } = res.data
        queryClient.clear()
        setAuth(access_token, refresh_token, user as AuthUser)
        navigate('/dashboard', { replace: true })
      } catch {
        // Fallback: backend endpoint not yet set up — use Firebase user directly
        const fbUser = credential.user
        const fallback: AuthUser = {
          user_id:   fbUser.uid,
          name:      fbUser.displayName ?? fbUser.email?.split('@')[0] ?? 'User',
          email:     fbUser.email ?? '',
          role:      'organizer',
          is_active: true,
        }
        queryClient.clear()
        setAuth(firebaseToken, '', fallback)
        navigate('/dashboard', { replace: true })
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Sign-in failed'
      setSocialErr(msg)
    } finally {
      setSocialLoad(null)
    }
  }

  return (
    <div className="flex min-h-screen bg-app-bg">
      {/* ── Left branding panel ─────────────────────────────────────────────── */}
      <div className="hidden lg:flex lg:w-[45%] flex-col justify-between bg-app-overlay p-12 relative overflow-hidden border-r border-app-border">
        <div className="absolute top-1/3 left-1/2 h-80 w-80 -translate-x-1/2 rounded-full bg-brand-600/10 blur-3xl pointer-events-none" />
        <div className="absolute bottom-1/4 right-0 h-48 w-48 rounded-full bg-purple-600/8 blur-3xl pointer-events-none" />

        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 shadow-glow-sm">
            <Zap size={16} className="text-white" />
          </div>
          <span className="text-sm font-bold text-tx-primary">MeetExec</span>
        </Link>

        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          className="relative"
        >
          <h2 className="text-3xl font-bold text-tx-primary leading-tight">
            Turn meetings into<br />executed action.
          </h2>
          <p className="mt-4 text-base text-tx-body leading-relaxed">
            AI-powered transcription, task extraction, and automatic follow-up — so nothing slips through the cracks.
          </p>

          <AnimatedFeatureSteps />
          <RotatingTestimonial />
        </motion.div>

        <p className="text-xs text-tx-disabled relative">© 2025 MeetExec. All rights reserved.</p>
      </div>

      {/* ── Right form panel ──────────────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.4 }}
        className="flex flex-1 flex-col items-center justify-center bg-app-bg px-6 py-12"
      >
        <div className="w-full max-w-sm">
          <Link to="/" className="mb-8 flex items-center gap-2 lg:hidden">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600">
              <Zap size={16} className="text-white" />
            </div>
            <span className="text-sm font-bold text-tx-primary">MeetExec</span>
          </Link>

          <div className="mb-8">
            <h1 className="text-2xl font-bold text-tx-primary">Welcome back</h1>
            <p className="mt-1.5 text-sm text-tx-body">Sign in to your account to continue</p>
          </div>

          {/* Social OAuth buttons */}
          <div className="mb-6 space-y-3">
            <button
              type="button"
              onClick={() => handleSocialLogin('google')}
              disabled={socialLoad !== null}
              className="flex w-full items-center justify-center gap-3 rounded-xl border border-app-border bg-app-surface py-2.5 text-sm font-medium text-tx-body hover:bg-app-hover hover:border-tx-muted active:scale-[0.98] disabled:opacity-60 transition-all"
            >
              {socialLoad === 'google' ? (
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-tx-muted border-t-transparent" />
              ) : (
                <svg viewBox="0 0 24 24" width="18" height="18">
                  <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/>
                  <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
                  <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
                  <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
                </svg>
              )}
              Continue with Google
            </button>

            <button
              type="button"
              onClick={() => handleSocialLogin('apple')}
              disabled={socialLoad !== null}
              className="flex w-full items-center justify-center gap-3 rounded-xl border border-app-border bg-app-surface py-2.5 text-sm font-medium text-tx-body hover:bg-app-hover hover:border-tx-muted active:scale-[0.98] disabled:opacity-60 transition-all"
            >
              {socialLoad === 'apple' ? (
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-tx-muted border-t-transparent" />
              ) : (
                <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor">
                  <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.7 9.05 7.4c1.39.07 2.36.74 3.18.77 1.21-.24 2.37-.93 3.67-.84 1.56.12 2.73.72 3.5 1.9-3.23 1.94-2.67 5.9.65 7.17-.53 1.37-1.19 2.7-3 3.88zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/>
                </svg>
              )}
              Continue with Apple
            </button>

            {socialErr && (
              <p className="text-center text-xs text-red-400">{socialErr}</p>
            )}
          </div>

          {/* Divider */}
          <div className="mb-6 flex items-center gap-3">
            <div className="flex-1 border-t border-app-border" />
            <span className="text-xs text-tx-muted">or sign in with email</span>
            <div className="flex-1 border-t border-app-border" />
          </div>

          <form onSubmit={handleSubmit((data) => login(data))} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-tx-body">Email address</label>
              <input
                type="email"
                autoComplete="email"
                placeholder="you@company.com"
                {...register('email', {
                  required: 'Email is required',
                  pattern: { value: /^\S+@\S+$/, message: 'Enter a valid email' },
                })}
                className={`w-full rounded-xl border px-4 py-2.5 text-sm text-tx-primary bg-app-surface outline-none transition-all placeholder:text-tx-disabled focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 ${
                  errors.email ? 'border-red-500/60 bg-red-500/5' : 'border-app-border hover:border-tx-muted'
                }`}
              />
              {errors.email && <p className="mt-1 text-xs text-red-400">{errors.email.message}</p>}
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-sm font-medium text-tx-body">Password</label>
                <a href="#" className="text-xs font-medium text-brand-600 hover:text-brand-700">Forgot password?</a>
              </div>
              <div className="relative">
                <input
                  type={showPwd ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="••••••••"
                  {...register('password', { required: 'Password is required' })}
                  className={`w-full rounded-xl border px-4 py-2.5 pr-10 text-sm text-tx-primary bg-app-surface outline-none transition-all placeholder:text-tx-disabled focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 ${
                    errors.password ? 'border-red-500/60 bg-red-500/5' : 'border-app-border hover:border-tx-muted'
                  }`}
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-tx-muted hover:text-tx-body"
                >
                  {showPwd ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
              {errors.password && <p className="mt-1 text-xs text-red-400">{errors.password.message}</p>}
            </div>

            {loginError && getErrorMessage(loginError) === '__EMAIL_NOT_VERIFIED__' ? (
              <div className="rounded-xl border border-yellow-500/30 bg-yellow-500/10 px-4 py-3 text-sm text-yellow-400">
                <p className="font-medium">Email not verified.</p>
                <p className="mt-0.5 text-xs">
                  Check your inbox or{' '}
                  <button
                    type="button"
                    className="underline hover:text-yellow-300"
                    onClick={async () => {
                      const email = getUnverifiedEmail(loginError)
                      if (email) {
                        const { authApi } = await import('@/lib/api')
                        await authApi.resendVerification(email)
                      }
                    }}
                  >
                    resend verification email
                  </button>
                  .
                </p>
              </div>
            ) : loginError && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                {getErrorMessage(loginError)}
              </div>
            )}

            <button
              type="submit"
              disabled={isLoggingIn}
              className="group flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-glow-sm hover:bg-brand-500 hover:shadow-glow-md active:scale-[0.98] disabled:opacity-60 transition-all duration-150"
            >
              {isLoggingIn ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  Signing in…
                </>
              ) : (
                <>
                  Sign in
                  <ArrowRight size={15} className="group-hover:translate-x-0.5 transition-transform" />
                </>
              )}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-tx-muted">
            Don't have an account?{' '}
            <Link to="/register" className="font-semibold text-brand-600 hover:text-brand-700">
              Create one free
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  )
}
