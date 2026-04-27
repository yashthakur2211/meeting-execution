import { useEffect, useState, useRef } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { motion, AnimatePresence } from 'framer-motion'
import { Zap, Eye, EyeOff, ArrowRight, Check, Mail } from 'lucide-react'
import { useAuthStore, type AuthUser } from '@/store/authStore'
import { useAuth } from '@/hooks/useAuth'
import { authApi } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import {
  signInWithGoogle as firebaseGoogle,
  signInWithApple  as firebaseApple,
} from '@/lib/firebase'

interface FormData {
  name:            string
  email:           string
  password:        string
  confirmPassword: string
  terms:           boolean
}

function getErrorMessage(error: unknown): string {
  const e = error as { response?: { data?: { detail?: string; error?: string } } }
  return e?.response?.data?.detail || e?.response?.data?.error || 'Registration failed. Please try again.'
}

const STEPS = [
  { step: '01', label: 'Upload your recording', desc: 'MP3, MP4, WAV, WEBM — up to 500 MB'             },
  { step: '02', label: 'AI extracts tasks',     desc: 'GPT-4o identifies action items & owners'         },
  { step: '03', label: 'Emails go out',         desc: 'Each assignee gets a personalised task link'     },
]

const REG_TESTIMONIALS = [
  { quote: 'Getting started took 3 minutes. First meeting processed itself.',         name: 'Tom Burch',  role: 'CTO · LayerStack',     initials: 'TB', gradient: 'from-brand-500 to-cyan-500'  },
  { quote: "Every action item from the kickoff was in my team's inbox before EOD.",   name: 'Lena Vogel', role: 'PMO · BrightPath',     initials: 'LV', gradient: 'from-cyan-500 to-sky-500'    },
  { quote: 'I used to spend an hour writing meeting notes. Now zero.',                name: 'Dev Patel',  role: 'Founder · SyncForge',  initials: 'DP', gradient: 'from-sky-500 to-brand-600'   },
]

function AnimatedSteps() {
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
        const next = (s + 1) % STEPS.length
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
      {STEPS.map(({ step, label, desc }, i) => {
        const isActive    = i === activeStep
        const isCompleted = i < activeStep
        const isLast      = i === STEPS.length - 1

        return (
          <div key={step} className="flex gap-4">
            <div className="flex flex-col items-center">
              {/* Step circle */}
              <div className={`relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 text-xs font-bold transition-all duration-500 ${
                isActive
                  ? 'border-brand-500 bg-brand-500 text-white scale-110 shadow-[0_0_0_4px_rgba(37,99,235,0.15)]'
                  : isCompleted
                  ? 'border-brand-300 bg-brand-50 text-brand-600'
                  : 'border-slate-200 bg-white text-slate-400'
              }`}>
                {isCompleted ? <Check size={14} strokeWidth={3} /> : step}
                {isActive && (
                  <span className="absolute inset-0 rounded-full animate-ping opacity-25 bg-brand-500" />
                )}
              </div>

              {/* Connector line with fill */}
              {!isLast && (
                <div className="relative my-1 w-0.5 flex-1 overflow-hidden rounded-full bg-slate-200" style={{ minHeight: 28 }}>
                  <motion.div
                    className="absolute top-0 w-full rounded-full bg-brand-400"
                    initial={{ height: '0%' }}
                    animate={{ height: isCompleted ? '100%' : isActive ? `${progress}%` : '0%' }}
                    transition={{ duration: 0.05, ease: 'linear' }}
                  />
                </div>
              )}
            </div>

            {/* Text */}
            <div className={`pb-7 transition-all duration-300 ${isActive ? 'opacity-100' : 'opacity-45'}`}>
              <p className={`text-sm font-semibold transition-colors duration-300 ${isActive ? 'text-tx-primary' : 'text-tx-body'}`}>
                {label}
              </p>
              <p className={`text-xs mt-0.5 transition-colors duration-300 ${isActive ? 'text-tx-body' : 'text-tx-muted'}`}>
                {desc}
              </p>
            </div>
          </div>
        )
      })}
    </div>
  )
}

function RotatingTestimonialReg() {
  const [index, setIndex] = useState(0)

  useEffect(() => {
    const t = setInterval(() => setIndex((i) => (i + 1) % REG_TESTIMONIALS.length), 5000)
    return () => clearInterval(t)
  }, [])

  const t = REG_TESTIMONIALS[index]

  return (
    <div className="mt-6 rounded-2xl border border-app-border bg-app-surface/60 p-5 min-h-[100px] relative overflow-hidden">
      <AnimatePresence mode="wait">
        <motion.div
          key={index}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -10 }}
          transition={{ duration: 0.35, ease: 'easeInOut' }}
        >
          <p className="text-sm italic text-tx-body leading-relaxed">"{t.quote}"</p>
          <div className="mt-3 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className={`flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br ${t.gradient} text-xs font-bold text-white`}>
                {t.initials}
              </div>
              <div>
                <div className="text-xs font-semibold text-tx-primary">{t.name}</div>
                <div className="text-xs text-tx-muted">{t.role}</div>
              </div>
            </div>
            <div className="flex gap-1.5">
              {REG_TESTIMONIALS.map((_, i) => (
                <button key={i} onClick={() => setIndex(i)}
                  className={`h-1.5 rounded-full transition-all duration-300 ${i === index ? 'w-4 bg-brand-500' : 'w-1.5 bg-slate-300'}`}
                />
              ))}
            </div>
          </div>
        </motion.div>
      </AnimatePresence>
    </div>
  )
}

export function RegisterPage() {
  const { register: registerUser, isRegistering, registerError } = useAuth()
  const { isAuthenticated, logout: storeLogout, setAuth } = useAuthStore()
  const navigate        = useNavigate()
  const [showPwd,        setShowPwd]        = useState(false)
  const [socialErr,      setSocialErr]      = useState('')
  const [socialLoad,     setSocialLoad]     = useState<'google' | 'apple' | null>(null)
  const [registeredEmail, setRegisteredEmail] = useState<string | null>(null)

  useEffect(() => {
    storeLogout()
    queryClient.clear()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (isAuthenticated()) navigate('/dashboard', { replace: true })
  }, [isAuthenticated, navigate])

  const { register, handleSubmit, watch, formState: { errors } } = useForm<FormData>()
  const passwordValue = watch('password', '')

  const pwdRules = [
    { label: 'At least 8 characters',  met: passwordValue.length >= 8 },
    { label: 'One uppercase letter',    met: /[A-Z]/.test(passwordValue) },
    { label: 'One lowercase letter',    met: /[a-z]/.test(passwordValue) },
    { label: 'One number',              met: /\d/.test(passwordValue) },
    { label: 'One special character',   met: /[^A-Za-z0-9]/.test(passwordValue) },
  ]
  const strength = pwdRules.filter((r) => r.met).length
  const strengthLabel = strength <= 1 ? 'Weak' : strength <= 3 ? 'Fair' : strength === 4 ? 'Good' : 'Strong'
  const strengthColor = strength <= 1 ? 'bg-red-500' : strength <= 3 ? 'bg-yellow-500' : strength === 4 ? 'bg-brand-500' : 'bg-emerald-500'

  const onSubmit = ({ name, email, password }: FormData) => {
    registerUser({ name, email, password }, {
      onSuccess: () => setRegisteredEmail(email),
    })
  }

  async function handleSocialLogin(provider: 'google' | 'apple') {
    setSocialErr('')
    setSocialLoad(provider)
    try {
      const credential = provider === 'google' ? await firebaseGoogle() : await firebaseApple()
      const firebaseToken = await credential.user.getIdToken()

      try {
        const res = await authApi.socialLogin({ firebase_token: firebaseToken, provider })
        const { access_token, refresh_token, user } = res.data
        queryClient.clear()
        setAuth(access_token, refresh_token, user as AuthUser)
        navigate('/dashboard', { replace: true })
      } catch {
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

  if (registeredEmail) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-app-bg px-6">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-sm text-center"
        >
          <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-600/15">
            <Mail size={28} className="text-brand-400" />
          </div>
          <h1 className="text-2xl font-bold text-tx-primary">Check your email</h1>
          <p className="mt-3 text-sm text-tx-body leading-relaxed">
            We sent a verification link to{' '}
            <span className="font-semibold text-tx-primary">{registeredEmail}</span>.
            Click the link to activate your account.
          </p>
          <p className="mt-6 text-xs text-tx-muted">
            Didn't receive it?{' '}
            <button
              type="button"
              className="text-brand-600 hover:text-brand-700 font-medium"
              onClick={async () => {
                const { authApi } = await import('@/lib/api')
                await authApi.resendVerification(registeredEmail)
              }}
            >
              Resend email
            </button>
          </p>
          <p className="mt-4 text-xs text-tx-muted">
            <Link to="/login" className="text-brand-600 hover:text-brand-700">Back to sign in</Link>
          </p>
        </motion.div>
      </div>
    )
  }

  return (
    <div className="flex min-h-screen bg-app-bg">
      {/* ── Left branding panel ─────────────────────────────────────────────── */}
      <div className="hidden lg:flex lg:w-[45%] flex-col justify-between bg-app-overlay p-12 relative overflow-hidden border-r border-app-border">
        <div className="absolute bottom-0 right-0 h-72 w-72 rounded-full bg-brand-600/10 blur-3xl pointer-events-none" />
        <div className="absolute top-1/4 left-0 h-48 w-48 rounded-full bg-purple-600/8 blur-3xl pointer-events-none" />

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
            Get started in<br />2 minutes.
          </h2>
          <p className="mt-4 text-base text-tx-body leading-relaxed">
            Join teams that never let a meeting action item fall through the cracks again.
          </p>

          <AnimatedSteps />
          <RotatingTestimonialReg />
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
            <h1 className="text-2xl font-bold text-tx-primary">Create your account</h1>
            <p className="mt-1.5 text-sm text-tx-body">Free to get started — no credit card required</p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {/* Full name */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-tx-body">Full name</label>
              <input
                type="text"
                autoComplete="name"
                placeholder="Jane Smith"
                {...register('name', {
                  required: 'Name is required',
                  minLength: { value: 2, message: 'At least 2 characters' },
                })}
                className={`w-full rounded-xl border px-4 py-2.5 text-sm text-tx-primary bg-app-surface outline-none transition-all placeholder:text-tx-disabled focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 ${
                  errors.name ? 'border-red-500/60 bg-red-500/5' : 'border-app-border hover:border-tx-muted'
                }`}
              />
              {errors.name && <p className="mt-1 text-xs text-red-400">{errors.name.message}</p>}
            </div>

            {/* Email */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-tx-body">Work email</label>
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

            {/* Password */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-tx-body">Password</label>
              <div className="relative">
                <input
                  type={showPwd ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="Min. 8 characters"
                  {...register('password', {
                    required: 'Password is required',
                    validate: () =>
                      pwdRules.every((r) => r.met) || 'Password does not meet all requirements',
                  })}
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

            {/* Password strength */}
            {passwordValue.length > 0 && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex gap-1 flex-1">
                    {[1,2,3,4,5].map((i) => (
                      <div key={i} className={`h-1 flex-1 rounded-full transition-all duration-300 ${i <= strength ? strengthColor : 'bg-app-border'}`} />
                    ))}
                  </div>
                  <span className={`ml-3 text-xs font-medium ${strength <= 1 ? 'text-red-400' : strength <= 3 ? 'text-yellow-400' : strength === 4 ? 'text-brand-400' : 'text-emerald-400'}`}>
                    {strengthLabel}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-x-4 gap-y-1">
                  {pwdRules.map(({ label, met }) => (
                    <div key={label} className="flex items-center gap-1.5">
                      <div className={`h-1.5 w-1.5 rounded-full shrink-0 transition-colors ${met ? 'bg-emerald-400' : 'bg-app-border'}`} />
                      <span className={`text-xs transition-colors ${met ? 'text-emerald-400' : 'text-tx-muted'}`}>{label}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Confirm password */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-tx-body">Confirm password</label>
              <input
                type="password"
                autoComplete="new-password"
                placeholder="••••••••"
                {...register('confirmPassword', {
                  required: 'Please confirm your password',
                  validate: (v) => v === watch('password') || 'Passwords do not match',
                })}
                className={`w-full rounded-xl border px-4 py-2.5 text-sm text-tx-primary bg-app-surface outline-none transition-all placeholder:text-tx-disabled focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 ${
                  errors.confirmPassword ? 'border-red-500/60 bg-red-500/5' : 'border-app-border hover:border-tx-muted'
                }`}
              />
              {errors.confirmPassword && <p className="mt-1 text-xs text-red-400">{errors.confirmPassword.message}</p>}
            </div>

            {/* Terms */}
            <label className="flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                {...register('terms', { required: 'You must accept the terms' })}
                className="mt-0.5 h-4 w-4 shrink-0 rounded border-app-border accent-brand-600 bg-app-surface"
              />
              <span className="text-xs text-tx-muted">
                I agree to the{' '}
                <a href="#" className="text-brand-600 hover:text-brand-700 hover:underline">Terms of Service</a>
                {' '}and{' '}
                <a href="#" className="text-brand-600 hover:text-brand-700 hover:underline">Privacy Policy</a>
              </span>
            </label>
            {errors.terms && <p className="-mt-2 text-xs text-red-400">{errors.terms.message}</p>}

            {/* Error */}
            {registerError && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                {getErrorMessage(registerError)}
              </div>
            )}

            {/* Submit */}
            <button
              type="submit"
              disabled={isRegistering}
              className="group flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-glow-sm hover:bg-brand-500 hover:shadow-glow-md active:scale-[0.98] disabled:opacity-60 transition-all duration-150"
            >
              {isRegistering ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  Creating account…
                </>
              ) : (
                <>
                  Create account
                  <ArrowRight size={15} className="group-hover:translate-x-0.5 transition-transform" />
                </>
              )}
            </button>
          </form>

          {/* Divider */}
          <div className="my-6 flex items-center gap-3">
            <div className="flex-1 border-t border-app-border" />
            <span className="text-xs text-tx-muted">or sign up with</span>
            <div className="flex-1 border-t border-app-border" />
          </div>

          {/* Social OAuth buttons */}
          <div className="space-y-3">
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

          <p className="mt-6 text-center text-sm text-tx-muted">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-brand-600 hover:text-brand-700">
              Sign in
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  )
}
