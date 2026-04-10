/**
 * Public no-login task update page.
 * Reached via the secure email link: /tasks/update?token=xxx&status=done
 */

import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { tasksApi } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import type { TaskStatus, TokenValidationResponse } from '@/types'

const STATUS_LABELS: Record<string, string> = {
  done:    'Mark as Done',
  blocked: 'Mark as Blocked',
}

const STATUS_DESCRIPTIONS: Record<string, string> = {
  done:    "You're confirming that this task is complete.",
  blocked: "You're letting your organizer know you're blocked and can't proceed.",
}

export function TaskUpdatePage() {
  const [params]  = useSearchParams()
  const token     = params.get('token') ?? ''
  const status    = (params.get('status') ?? 'done') as TaskStatus
  const [comment, setComment] = useState('')
  const [done,    setDone]    = useState(false)

  const { data: tokenInfo, isLoading, isError } = useQuery<TokenValidationResponse>({
    queryKey: ['task-token', token],
    queryFn:  () => tasksApi.validateToken(token).then((r) => r.data),
    enabled:  Boolean(token),
    retry:    false,
  })

  const updateMutation = useMutation({
    mutationFn: () => tasksApi.applyTokenUpdate(token, status, comment || undefined),
    onSuccess:  () => setDone(true),
  })

  if (!token)            return <ErrorScreen message="Invalid link — no token provided." />
  if (isLoading)         return <LoadingScreen />
  if (isError)           return <ErrorScreen message="This link is invalid or has already been used." />
  if (tokenInfo?.is_expired)  return <ErrorScreen message="This link has expired. Please contact your meeting organizer for a new link." />
  if (tokenInfo?.is_revoked)  return <ErrorScreen message="This link has been revoked." />
  if (['done', 'cancelled', 'blocked'].includes(tokenInfo?.current_status ?? '')) {
    return <AlreadyDoneScreen status={tokenInfo!.current_status} />
  }

  if (done) {
    return (
      <Shell>
        <div className="text-center">
          <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100">
            <CheckIcon className="h-8 w-8 text-emerald-600" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">
            {status === 'done' ? 'Task marked as done!' : 'Blocked status recorded'}
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Your organizer has been notified. You can close this tab.
          </p>
        </div>
      </Shell>
    )
  }

  return (
    <Shell>
      {/* Status pill */}
      <div className="mb-5">
        <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ring-1 ${
          status === 'done'
            ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
            : 'bg-red-50 text-red-700 ring-red-200'
        }`}>
          <span className={`h-1.5 w-1.5 rounded-full ${status === 'done' ? 'bg-emerald-500' : 'bg-red-500'}`} />
          {STATUS_LABELS[status] ?? status}
        </span>
        <h1 className="mt-3 text-xl font-bold text-slate-900">Confirm task update</h1>
        <p className="mt-1 text-sm text-slate-500">{STATUS_DESCRIPTIONS[status]}</p>
      </div>

      {/* Task card */}
      <div className="mb-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
        <p className="text-sm font-medium text-slate-900">{tokenInfo!.description}</p>
        {tokenInfo!.due_date && (
          <p className="mt-1.5 text-xs text-slate-400">
            Due: <span className="font-medium text-slate-600">{tokenInfo!.due_date}</span>
          </p>
        )}
      </div>

      {/* Comment for blocked */}
      {status === 'blocked' && (
        <div className="mb-5">
          <label className="mb-1.5 block text-sm font-medium text-slate-700">
            What's blocking you?{' '}
            <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <textarea
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            rows={3}
            placeholder="Describe what's blocking you…"
            className="w-full resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 shadow-sm placeholder:text-slate-400 hover:border-slate-400 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
        </div>
      )}

      {updateMutation.isError && (
        <div className="mb-4 rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700">
          Something went wrong. Please try again.
        </div>
      )}

      <Button
        className="w-full"
        size="lg"
        variant={status === 'blocked' ? 'danger' : 'primary'}
        loading={updateMutation.isPending}
        onClick={() => updateMutation.mutate()}
      >
        {STATUS_LABELS[status] ?? 'Confirm'}
      </Button>
    </Shell>
  )
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 shadow-card">
        {/* Brand */}
        <div className="mb-7 flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500">
            <BoltIcon className="h-4 w-4 text-white" />
          </div>
          <span className="text-sm font-semibold text-slate-900">MeetExec</span>
        </div>
        {children}
      </div>
    </div>
  )
}

function ErrorScreen({ message }: { message: string }) {
  return (
    <Shell>
      <div className="text-center">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-red-100">
          <XIcon className="h-8 w-8 text-red-500" />
        </div>
        <h1 className="text-xl font-bold text-slate-900">Link unavailable</h1>
        <p className="mt-2 text-sm text-slate-500">{message}</p>
      </div>
    </Shell>
  )
}

function AlreadyDoneScreen({ status }: { status: TaskStatus }) {
  return (
    <Shell>
      <div className="text-center">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-slate-100">
          <CheckIcon className="h-8 w-8 text-slate-400" />
        </div>
        <h1 className="text-xl font-bold text-slate-900">Already updated</h1>
        <p className="mt-2 text-sm text-slate-500">
          This task is already marked as{' '}
          <span className="font-semibold text-slate-700">{status}</span>.
        </p>
      </div>
    </Shell>
  )
}

function LoadingScreen() {
  return (
    <Shell>
      <div className="flex items-center justify-center py-10">
        <div className="h-7 w-7 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      </div>
    </Shell>
  )
}

function BoltIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M13 3L4 14h7l-1 7 9-11h-7l1-7z" />
    </svg>
  )
}

function CheckIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
    </svg>
  )
}

function XIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
    </svg>
  )
}
