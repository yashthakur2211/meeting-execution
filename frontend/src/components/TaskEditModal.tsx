import { useEffect, useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useUpdateTask, useApproveTask } from '@/hooks/useTasks'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Badge } from '@/components/ui/Badge'
import { clsx } from 'clsx'
import type { Attendee, Task } from '@/types'

// ── Timeline quick-pick helper ─────────────────────────────────────────────────

const TIMELINE_OPTIONS = [
  { label: '3 h',  hours: 3 },
  { label: '6 h',  hours: 6 },
  { label: '3 d',  hours: 72 },
  { label: '6 d',  hours: 144 },
  { label: '1 wk', hours: 168 },
] as const

function hoursToDateString(hours: number): string {
  const d = new Date(Date.now() + hours * 3_600_000)
  return d.toISOString().split('T')[0] // YYYY-MM-DD
}

interface Props {
  task:      Task
  meetingId: string
  attendees?: Attendee[]
  onClose:   () => void
}

interface FormData {
  description: string
  due_date:    string
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const CONFIDENCE_TIERS = [
  { min: 0.7, bar: 'bg-emerald-500', label: 'High',   text: 'text-emerald-700', bg: 'bg-emerald-50', ring: 'ring-emerald-200' },
  { min: 0.4, bar: 'bg-amber-500',   label: 'Medium', text: 'text-amber-700',   bg: 'bg-amber-50',   ring: 'ring-amber-200'   },
  { min: 0,   bar: 'bg-red-400',     label: 'Low',    text: 'text-red-700',     bg: 'bg-red-50',     ring: 'ring-red-200'     },
]

function confidenceTier(c: number | null) {
  if (c === null) return CONFIDENCE_TIERS[2]
  return CONFIDENCE_TIERS.find((t) => c >= t.min) ?? CONFIDENCE_TIERS[2]
}

/** Parse the stored comma-separated string into an array of emails. */
function parseEmails(raw: string | null | undefined): string[] {
  if (!raw) return []
  return raw.split(',').map((e) => e.trim()).filter(Boolean)
}

export function TaskEditModal({ task, meetingId, attendees = [], onClose }: Props) {
  const updateMutation  = useUpdateTask()
  const approveMutation = useApproveTask(meetingId)

  // ── Multi-email tag state ───────────────────────────────────────────────────
  const [emails, setEmails]       = useState<string[]>(() => parseEmails(task.assignee_email))
  const [emailInput, setEmailInput] = useState('')
  const [emailError, setEmailError] = useState('')
  const emailInputRef = useRef<HTMLInputElement>(null)

  const { register, handleSubmit, reset, setValue, formState: { errors, isDirty } } = useForm<FormData>({
    defaultValues: {
      description: task.description,
      due_date:    task.due_date ?? '',
    },
  })

  useEffect(() => {
    reset({ description: task.description, due_date: task.due_date ?? '' })
    setEmails(parseEmails(task.assignee_email))
    setEmailInput('')
    setEmailError('')
  }, [task.task_id, reset])

  // ── Email tag helpers ───────────────────────────────────────────────────────
  const commitEmail = () => {
    const val = emailInput.trim()
    if (!val) return
    if (!EMAIL_RE.test(val)) { setEmailError('Invalid email address'); return }
    if (emails.includes(val)) { setEmailError('Already added'); return }
    setEmails((prev) => [...prev, val])
    setEmailInput('')
    setEmailError('')
  }

  const removeEmail = (email: string) => setEmails((prev) => prev.filter((e) => e !== email))

  const handleEmailKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',' || e.key === 'Tab') {
      e.preventDefault()
      commitEmail()
    } else if (e.key === 'Backspace' && !emailInput && emails.length) {
      setEmails((prev) => prev.slice(0, -1))
    }
  }

  // ── Form dirty check: include emails change ─────────────────────────────────
  const originalEmails = parseEmails(task.assignee_email).join(',')
  const currentEmails  = emails.join(',')
  const isFormDirty    = isDirty || originalEmails !== currentEmails

  // ── Submit ──────────────────────────────────────────────────────────────────
  const onSave = async (data: FormData) => {
    await updateMutation.mutateAsync({
      taskId:         task.task_id,
      meetingId,
      description:    data.description.trim(),
      assignee_email: emails.length ? emails.join(',') : undefined,
      due_date:       data.due_date || null,
    })
    onClose()
  }

  // Save any edits first, then approve in one click.
  const onSaveAndApprove = handleSubmit(async (data) => {
    if (isFormDirty) {
      await updateMutation.mutateAsync({
        taskId:         task.task_id,
        meetingId,
        description:    data.description.trim(),
        assignee_email: emails.length ? emails.join(',') : undefined,
        due_date:       data.due_date || null,
      })
    }
    await approveMutation.mutateAsync(task.task_id)
    onClose()
  })

  const conf       = task.confidence
  const tier       = confidenceTier(conf)
  const canApprove = !['approved', 'active', 'done', 'cancelled'].includes(task.status)

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 backdrop-blur-sm sm:items-center p-4">
      <div className="w-full max-w-lg overflow-hidden rounded-xl bg-white shadow-modal animate-slide-up">

        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
          <h2 className="text-base font-semibold text-slate-900">Edit Task</h2>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600"
          >
            <XIcon className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <form onSubmit={handleSubmit(onSave)}>
          <div className="space-y-4 px-6 py-5">

            {/* Confidence indicator */}
            {conf !== null && (
              <div className={clsx('flex items-center gap-3 rounded-xl p-3.5 ring-1', tier.bg, tier.ring)}>
                <div className="flex-1">
                  <div className="mb-1.5 flex items-center justify-between">
                    <span className={clsx('text-xs font-semibold', tier.text)}>
                      AI Confidence — {tier.label}
                    </span>
                    <span className={clsx('text-xs font-mono font-semibold', tier.text)}>
                      {Math.round(conf * 100)}%
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/60">
                    <div
                      className={clsx('h-full rounded-full transition-all', tier.bar)}
                      style={{ width: `${conf * 100}%` }}
                    />
                  </div>
                </div>
                <Badge variant={
                  task.status === 'needs_confirmation' ? 'warning' :
                  task.status === 'approved' ? 'info' : 'default'
                } dot>
                  {task.status.replace(/_/g, ' ')}
                </Badge>
              </div>
            )}

            {/* Follow-up context (read-only) */}
            {task.task_type === 'follow_up' && (
              <div className="rounded-lg border border-violet-100 bg-violet-50 px-4 py-3 space-y-1.5">
                <p className="text-xs font-semibold text-violet-700 uppercase tracking-wide">Follow-up Task</p>
                {task.trigger_type === 'event' && task.trigger_condition && (
                  <p className="text-xs text-violet-700">
                    <span className="font-medium">Waiting for: </span>
                    {task.trigger_condition}
                  </p>
                )}
                {task.expected_outcome && (
                  <p className="text-xs text-violet-700">
                    <span className="font-medium">Done when: </span>
                    {task.expected_outcome}
                  </p>
                )}
              </div>
            )}

            {/* Timeline quick-pick (follow-ups only, when not yet approved) */}
            {task.task_type === 'follow_up' && canApprove && (
              <div>
                <p className="mb-2 text-xs font-medium text-slate-500">
                  Quick-set deadline <span className="font-normal text-slate-400">(from now)</span>
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {TIMELINE_OPTIONS.map(({ label, hours }) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => setValue('due_date', hoursToDateString(hours), { shouldDirty: true })}
                      className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium text-slate-600 hover:border-brand-400 hover:bg-brand-50 hover:text-brand-700 transition-colors"
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Owner reason */}
            {task.owner_reason && (
              <p className="text-xs text-slate-400">
                Owner reason:{' '}
                <span className="font-medium text-slate-600">
                  {task.owner_reason.replace(/_/g, ' ')}
                </span>
              </p>
            )}

            {/* Description */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">Description</label>
              <textarea
                rows={3}
                className={clsx(
                  'w-full resize-none rounded-lg border px-3 py-2 text-sm shadow-sm transition-colors',
                  'placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent',
                  errors.description
                    ? 'border-red-400 bg-red-50'
                    : 'border-slate-300 hover:border-slate-400',
                )}
                {...register('description', {
                  required:  'Description is required',
                  minLength: { value: 3, message: 'Too short' },
                })}
              />
              {errors.description && (
                <p className="mt-1 text-xs text-red-600">{errors.description.message}</p>
              )}
            </div>

            {/* Quick-pick from meeting attendees */}
            {attendees.length > 0 && (
              <div>
                <p className="mb-1.5 text-xs font-medium text-slate-500">
                  Pick from meeting attendees
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {attendees.map((a) => {
                    const isAdded = emails.includes(a.email)
                    return (
                      <button
                        key={a.attendance_id}
                        type="button"
                        onClick={() => {
                          if (!isAdded) {
                            setEmails((prev) => [...prev, a.email])
                          } else {
                            setEmails((prev) => prev.filter((e) => e !== a.email))
                          }
                          setEmailError('')
                        }}
                        className={clsx(
                          'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 transition-colors',
                          isAdded
                            ? 'bg-brand-600 text-white ring-brand-600'
                            : 'bg-white text-slate-700 ring-slate-200 hover:ring-brand-400 hover:text-brand-700'
                        )}
                      >
                        <span className="flex h-4 w-4 items-center justify-center rounded-full bg-white/20 text-[10px] font-semibold">
                          {(a.name ?? a.email)[0].toUpperCase()}
                        </span>
                        {a.name ?? a.email.split('@')[0]}
                        {isAdded && <span className="ml-0.5 opacity-70">✓</span>}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Multi-assignee email tags */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Assignees
                <span className="ml-1.5 font-normal text-slate-400 text-xs">
                  (press Enter or comma to add)
                </span>
              </label>

              {/* Tag container — click anywhere to focus the input */}
              <div
                className={clsx(
                  'flex min-h-[40px] flex-wrap items-center gap-1.5 rounded-lg border px-2.5 py-1.5 cursor-text transition-colors',
                  emailError
                    ? 'border-red-400 bg-red-50 ring-1 ring-red-300'
                    : 'border-slate-300 hover:border-slate-400 focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-500/20',
                )}
                onClick={() => emailInputRef.current?.focus()}
              >
                {emails.map((email) => (
                  <span
                    key={email}
                    className="inline-flex items-center gap-1 rounded-md bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700 ring-1 ring-brand-200"
                  >
                    {email}
                    <button
                      type="button"
                      onClick={(e) => { e.stopPropagation(); removeEmail(email) }}
                      className="ml-0.5 text-brand-400 hover:text-brand-700 leading-none"
                    >
                      ×
                    </button>
                  </span>
                ))}
                <input
                  ref={emailInputRef}
                  type="text"
                  value={emailInput}
                  onChange={(e) => { setEmailInput(e.target.value); setEmailError('') }}
                  onKeyDown={handleEmailKeyDown}
                  onBlur={commitEmail}
                  placeholder={emails.length === 0 ? 'assignee@example.com' : ''}
                  className="min-w-[160px] flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 outline-none"
                />
              </div>
              {emailError && (
                <p className="mt-1 text-xs text-red-600">{emailError}</p>
              )}
              {emails.length > 1 && (
                <p className="mt-1 text-xs text-slate-400">
                  {emails.length} assignees — each will receive a separate email.
                </p>
              )}
            </div>

            {/* Due date */}
            <Input
              label="Due date"
              type="date"
              error={errors.due_date?.message}
              {...register('due_date')}
            />

            {/* Errors */}
            {(updateMutation.isError || approveMutation.isError) && (
              <div className="rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700">
                Something went wrong. Please try again.
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end gap-2 border-t border-slate-100 px-6 py-4">
            <Button type="button" variant="secondary" size="sm" onClick={onClose}>
              Cancel
            </Button>
            {canApprove ? (
              <Button
                type="button"
                size="sm"
                loading={updateMutation.isPending || approveMutation.isPending}
                onClick={onSaveAndApprove}
              >
                {isFormDirty ? 'Save & Approve' : 'Approve Task'}
              </Button>
            ) : (
              <Button
                type="submit"
                size="sm"
                disabled={!isFormDirty}
                loading={updateMutation.isPending}
              >
                Save Changes
              </Button>
            )}
          </div>
        </form>
      </div>
    </div>
  )
}

function XIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
    </svg>
  )
}
