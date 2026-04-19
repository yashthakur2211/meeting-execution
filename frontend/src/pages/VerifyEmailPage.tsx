import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { CheckCircle2, XCircle, Loader2, Zap } from 'lucide-react'
import { authApi } from '@/lib/api'
import { useAuthStore, type AuthUser } from '@/store/authStore'
import { queryClient } from '@/lib/queryClient'

type State = 'loading' | 'success' | 'error'

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { setAuth } = useAuthStore()
  const [state, setState] = useState<State>('loading')
  const [errorMsg, setErrorMsg] = useState('')

  useEffect(() => {
    const token = searchParams.get('token')
    if (!token) {
      setErrorMsg('No verification token found in the link.')
      setState('error')
      return
    }

    authApi.verifyEmail(token)
      .then((res) => {
        const { access_token, refresh_token, user } = res.data
        queryClient.clear()
        setAuth(access_token, refresh_token, user as AuthUser)
        setState('success')
        setTimeout(() => navigate('/dashboard', { replace: true }), 2500)
      })
      .catch((err) => {
        const detail = err?.response?.data?.detail || err?.response?.data?.error
        setErrorMsg(
          typeof detail === 'string'
            ? detail
            : 'This link is invalid or has expired. Please request a new one.'
        )
        setState('error')
      })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="flex min-h-screen items-center justify-center bg-app-bg px-6">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-sm text-center"
      >
        <Link to="/" className="mb-8 inline-flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600">
            <Zap size={16} className="text-white" />
          </div>
          <span className="text-sm font-bold text-tx-primary">MeetExec</span>
        </Link>

        {state === 'loading' && (
          <>
            <Loader2 size={40} className="mx-auto mb-4 animate-spin text-brand-400" />
            <h1 className="text-xl font-bold text-tx-primary">Verifying your email…</h1>
          </>
        )}

        {state === 'success' && (
          <>
            <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-500/15">
              <CheckCircle2 size={32} className="text-emerald-400" />
            </div>
            <h1 className="text-2xl font-bold text-tx-primary">Email verified!</h1>
            <p className="mt-2 text-sm text-tx-body">Taking you to your dashboard…</p>
          </>
        )}

        {state === 'error' && (
          <>
            <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-red-500/15">
              <XCircle size={32} className="text-red-400" />
            </div>
            <h1 className="text-2xl font-bold text-tx-primary">Verification failed</h1>
            <p className="mt-2 text-sm text-tx-body">{errorMsg}</p>
            <div className="mt-6 space-y-2">
              <Link
                to="/register"
                className="block w-full rounded-xl bg-brand-600 py-2.5 text-sm font-semibold text-white hover:bg-brand-500 transition-colors"
              >
                Register again
              </Link>
              <Link
                to="/login"
                className="block w-full rounded-xl border border-app-border py-2.5 text-sm font-medium text-tx-body hover:bg-app-hover transition-colors"
              >
                Back to sign in
              </Link>
            </div>
          </>
        )}
      </motion.div>
    </div>
  )
}
