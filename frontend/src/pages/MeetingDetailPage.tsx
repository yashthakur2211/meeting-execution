import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { meetingsApi, tasksApi } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import { useStatusPoller } from '@/hooks/useStatusPoller'
import { useTasks, useApproveAllTasks } from '@/hooks/useTasks'
import { MeetingStatusStepper } from '@/components/MeetingStatusStepper'
import { SpeakerMappingModal } from '@/components/SpeakerMappingModal'
import { TaskEditModal } from '@/components/TaskEditModal'
import { AttendeesPanel } from '@/components/AttendeesPanel'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { clsx } from 'clsx'
import type { Attendee, BadgeVariant, Meeting, MeetingInsights, Task, TaskStatus, TranscriptSegment } from '@/types'

const TASK_STATUS_BADGE: Record<TaskStatus, BadgeVariant> = {
  pending_approval:   'warning',
  needs_confirmation: 'warning',
  approved:           'info',
  active:             'info',
  done:               'success',
  blocked:            'danger',
  cancelled:          'default',
}

type Tab = 'overview' | 'transcript' | 'tasks' | 'summary'

export function MeetingDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('overview')
  const [showSpeakerModal, setShowSpeakerModal] = useState(false)
  const [editingTask, setEditingTask] = useState<Task | null>(null)

  const { data: meeting, isLoading } = useQuery<Meeting>({
    queryKey: ['meeting', id],
    queryFn: () => meetingsApi.get(id!).then((r) => r.data),
    enabled: Boolean(id),
  })

  const { polledStatus, progressPercentage, isPolling } = useStatusPoller(
    id!,
    meeting?.status ?? 'pending'
  )
  const liveStatus = isPolling ? polledStatus : (meeting?.status ?? 'pending')

  const tasksEnabled = ['needs_review', 'active', 'completed', 'needs_confirmation'].includes(liveStatus)
  const { data: tasks = [] } = useTasks(id!, tasksEnabled)
  const approveAllMutation = useApproveAllTasks(id!)

  const { data: transcriptData } = useQuery({
    queryKey: ['transcript', id],
    queryFn: async () => {
      const { transcriptsApi } = await import('@/lib/api')
      return transcriptsApi.list(id!, 1, 200).then((r) => r.data)
    },
    enabled: tab === 'transcript' && Boolean(id),
  })
  const segments: TranscriptSegment[] = transcriptData?.items ?? []

  const { data: summaryData } = useQuery({
    queryKey: ['summary', id],
    queryFn: () => meetingsApi.getSummary(id!).then((r) => r.data),
    enabled: tab === 'summary' && Boolean(id),
  })

  const { data: insights } = useQuery<MeetingInsights>({
    queryKey: ['insights', id],
    queryFn: () => meetingsApi.getInsights(id!).then((r) => r.data),
    enabled: tab === 'summary' && Boolean(id),
  })

  const { data: attendanceData } = useQuery<{ items: Attendee[]; total: number }>({
    queryKey: ['attendance', id],
    queryFn: () => meetingsApi.getAttendance(id!).then((r) => r.data),
    enabled: Boolean(id),
  })
  const attendees: Attendee[] = attendanceData?.items ?? []

  const cancelMutation = useMutation({
    mutationFn: () => meetingsApi.cancel(id!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['meeting', id] })
      queryClient.invalidateQueries({ queryKey: ['meetings', 'list'] })
    },
  })

  const dispatchMutation = useMutation({
    mutationFn: () => meetingsApi.dispatch(id!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['meeting', id] })
      queryClient.invalidateQueries({ queryKey: ['tasks', id] })
    },
  })

  if (isLoading || !meeting) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="h-7 w-7 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      </div>
    )
  }

  const pendingCount     = tasks.filter((t) => t.status === 'pending_approval').length
  const showSpeakerAlert = liveStatus === 'needs_speaker_mapping'
  const showReviewAlert  = liveStatus === 'needs_review'
  // Send Emails is useful any time the meeting has tasks — not just on first review.
  // Organizers often reassign tasks after initial dispatch and need to re-send.
  const showSendEmails   = ['needs_review', 'active', 'completed', 'needs_confirmation'].includes(liveStatus)

  const tabs: { id: Tab; label: string; count?: number }[] = [
    { id: 'overview',   label: 'Overview' },
    { id: 'transcript', label: 'Transcript' },
    { id: 'tasks',      label: 'Tasks', count: tasks.length || undefined },
    { id: 'summary',    label: 'Summary' },
  ]

  return (
    <div className="min-h-full p-8">
      {/* Back */}
      <button
        onClick={() => navigate('/meetings')}
        className="mb-5 flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 transition-colors"
      >
        <ArrowLeftIcon className="h-3.5 w-3.5" />
        Meetings
      </button>

      {/* Title row */}
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{meeting.title}</h1>
          {meeting.meeting_confidence_score != null && (
            <p className="mt-1 text-xs text-slate-400">
              Avg. confidence:{' '}
              <span className="font-semibold text-slate-600">
                {Math.round(Number(meeting.meeting_confidence_score) * 100)}%
              </span>
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {liveStatus === 'processing' && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => cancelMutation.mutate()}
              loading={cancelMutation.isPending}
            >
              Stop Processing
            </Button>
          )}
          {showSpeakerAlert && (
            <Button size="sm" onClick={() => setShowSpeakerModal(true)}>
              Map Speakers
            </Button>
          )}
          {showReviewAlert && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => approveAllMutation.mutate()}
              loading={approveAllMutation.isPending}
            >
              Approve All ({pendingCount})
            </Button>
          )}
          {showSendEmails && (
            <Button
              size="sm"
              onClick={() => dispatchMutation.mutate()}
              loading={dispatchMutation.isPending}
            >
              Send Emails
            </Button>
          )}
        </div>
      </div>

      {/* Alert banners */}
      {showSpeakerAlert && (
        <div className="mb-6 flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3.5">
          <WarningIcon className="h-4 w-4 shrink-0 text-amber-500" />
          <p className="flex-1 text-sm text-amber-800">
            Speaker identities couldn't be resolved automatically. Map each speaker so tasks can be assigned correctly.
          </p>
          <Button size="sm" className="shrink-0" onClick={() => setShowSpeakerModal(true)}>
            Map Speakers
          </Button>
        </div>
      )}

      {showReviewAlert && (
        <div className="mb-6 flex items-center gap-3 rounded-xl border border-violet-200 bg-violet-50 px-4 py-3.5">
          <CheckCircleIcon className="h-4 w-4 shrink-0 text-violet-500" />
          <div className="flex-1">
            <p className="text-sm font-medium text-violet-900">
              AI extracted {tasks.length} action item{tasks.length !== 1 ? 's' : ''}.
            </p>
            <p className="text-xs text-violet-600">
              Review and approve tasks below, then send emails to assignees.
            </p>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="mb-6 flex border-b border-slate-200">
        {tabs.map(({ id: tid, label, count }) => (
          <button
            key={tid}
            onClick={() => setTab(tid)}
            className={clsx(
              'px-4 py-2.5 text-sm font-medium transition-colors',
              tab === tid
                ? '-mb-px border-b-2 border-brand-600 text-brand-700'
                : 'text-slate-500 hover:text-slate-700'
            )}
          >
            {label}
            {count != null && (
              <span className={clsx(
                'ml-1.5 rounded-full px-1.5 py-0.5 text-xs',
                tab === tid ? 'bg-brand-100 text-brand-700' : 'bg-slate-100 text-slate-500'
              )}>
                {count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* ── Overview ──────────────────────────────────────────────────────────── */}
      {tab === 'overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <MeetingStatusStepper status={liveStatus} progressPercentage={progressPercentage} />

            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
              <h3 className="mb-4 text-sm font-semibold text-slate-900">Meeting Stats</h3>
              <div className="space-y-3">
                <StatRow label="Total tasks"      value={tasks.length} />
                <StatRow label="Pending approval" value={pendingCount} />
                <StatRow label="Done"             value={tasks.filter((t) => t.status === 'done').length} />
                <StatRow label="Blocked"          value={tasks.filter((t) => t.status === 'blocked').length} />
                <StatRow label="Overdue"          value={tasks.filter((t) => t.is_overdue).length} danger />
              </div>
            </div>
          </div>

          <AttendeesPanel meetingId={id!} attendees={attendees} />
        </div>
      )}

      {/* ── Transcript ────────────────────────────────────────────────────────── */}
      {tab === 'transcript' && (
        <div className="rounded-xl border border-slate-200 bg-white shadow-card">
          {segments.length === 0 ? (
            <div className="py-14 text-center text-sm text-slate-400">
              {['processing', 'pending'].includes(liveStatus)
                ? 'Transcript will appear here once processing completes.'
                : 'No transcript available yet.'}
            </div>
          ) : (
            <div className="divide-y divide-slate-50">
              {segments.map((seg) => (
                <div key={seg.segment_id} className="flex gap-4 px-6 py-4">
                  <span className="w-28 shrink-0 pt-0.5 text-xs font-semibold text-brand-600">
                    {seg.speaker_label}
                  </span>
                  <p className="flex-1 text-sm leading-relaxed text-slate-700">{seg.text}</p>
                  {seg.start_time != null && (
                    <span className="ml-auto shrink-0 pt-0.5 text-xs tabular-nums text-slate-400">
                      {formatSeconds(seg.start_time)}
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Tasks ─────────────────────────────────────────────────────────────── */}
      {tab === 'tasks' && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card">
          {tasks.length === 0 ? (
            <div className="py-14 text-center text-sm text-slate-400">
              No tasks extracted yet.
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/60">
                  <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Task</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Assignee</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Due</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Priority</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Confidence</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Status</th>
                  <th className="px-6 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {tasks.map((task) => (
                  <tr
                    key={task.task_id}
                    className="group cursor-pointer transition-colors hover:bg-slate-50"
                    onClick={() => setEditingTask(task)}
                  >
                    <td className="px-6 py-4 max-w-xs">
                      <div className="flex items-start gap-2">
                        <p className="font-medium text-slate-900 line-clamp-2 group-hover:text-brand-700 transition-colors">
                          {task.description}
                        </p>
                        {task.task_type === 'follow_up' && (
                          <span className="mt-0.5 shrink-0 inline-flex items-center rounded-md bg-violet-50 px-1.5 py-0.5 text-[10px] font-semibold text-violet-700 ring-1 ring-violet-200">
                            Follow-up
                          </span>
                        )}
                      </div>
                      {task.is_overdue && (
                        <span className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-red-500">
                          <span className="h-1.5 w-1.5 rounded-full bg-red-500" />
                          Overdue
                        </span>
                      )}
                    </td>
                    <td className="px-6 py-4 max-w-[180px]">
                      {task.assignee_email ? (
                        <span className="truncate block text-slate-600">{task.assignee_email}</span>
                      ) : (
                        <InlineAssign
                          task={task}
                          attendees={attendees}
                          meetingId={id!}
                          onOpenModal={() => setEditingTask(task)}
                        />
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-slate-500">
                      {task.due_date ?? '—'}
                    </td>
                    <td className="px-6 py-4">
                      <PriorityBadge priority={task.priority} />
                    </td>
                    <td className="px-6 py-4">
                      <ConfidenceBar value={task.confidence} />
                    </td>
                    <td className="px-6 py-4">
                      <Badge variant={TASK_STATUS_BADGE[task.status]} dot>
                        {task.status.replace(/_/g, ' ')}
                      </Badge>
                    </td>
                    <td className="px-6 py-4 text-right">
                      <span className="text-xs font-medium text-slate-400 group-hover:text-brand-600 transition-colors">
                        Edit →
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* ── Summary ───────────────────────────────────────────────────────────── */}
      {tab === 'summary' && (
        <div className="max-w-2xl space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
            <h3 className="mb-3 text-sm font-semibold text-slate-900">AI Summary</h3>
            {summaryData?.content ? (
              <p className="text-sm leading-relaxed text-slate-700">{summaryData.content}</p>
            ) : (
              <p className="text-sm italic text-slate-400">
                {['processing', 'pending', 'needs_speaker_mapping'].includes(liveStatus)
                  ? 'Summary will be generated once processing completes.'
                  : 'No summary available.'}
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
            <h3 className="mb-4 text-sm font-semibold text-slate-900">Task Breakdown</h3>
            <div className="grid grid-cols-3 gap-3">
              {[
                { label: 'Total',    count: tasks.length,                                              color: 'text-slate-800' },
                { label: 'Approved', count: tasks.filter(t => ['approved','active'].includes(t.status)).length, color: 'text-sky-600' },
                { label: 'Done',     count: tasks.filter(t => t.status === 'done').length,             color: 'text-emerald-600' },
                { label: 'Blocked',  count: tasks.filter(t => t.status === 'blocked').length,          color: 'text-red-500' },
                { label: 'Overdue',  count: tasks.filter(t => t.is_overdue).length,                   color: 'text-red-500' },
                { label: 'Pending',  count: pendingCount,                                              color: 'text-amber-600' },
              ].map(({ label, count, color }) => (
                <div key={label} className="rounded-lg bg-slate-50 p-3 text-center">
                  <p className={clsx('text-2xl font-bold', color)}>{count}</p>
                  <p className="mt-0.5 text-xs text-slate-500">{label}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Decisions */}
          {insights && insights.decisions.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
              <h3 className="mb-4 text-sm font-semibold text-slate-900">Key Decisions</h3>
              <div className="space-y-3">
                {insights.decisions.map((d, i) => (
                  <div key={i} className="rounded-lg border border-sky-100 bg-sky-50 px-4 py-3">
                    <p className="text-sm font-medium text-sky-900">{d.decision}</p>
                    {d.context && (
                      <p className="mt-1 text-xs text-sky-600">{d.context}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Risks & Gaps */}
          {insights && insights.risks_or_gaps.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
              <h3 className="mb-4 text-sm font-semibold text-slate-900">Risks & Gaps</h3>
              <div className="space-y-3">
                {insights.risks_or_gaps.map((r, i) => (
                  <div key={i} className="rounded-lg border border-red-100 bg-red-50 px-4 py-3">
                    <p className="text-sm font-medium text-red-800">{r.issue}</p>
                    {r.impact && (
                      <p className="mt-1 text-xs text-red-500">Impact: {r.impact}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {tasks.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
              <h3 className="mb-4 text-sm font-semibold text-slate-900">Confidence Distribution</h3>
              <div className="space-y-3">
                {[
                  { label: 'High (≥70%)',    min: 0.7, max: 1.01, color: 'bg-emerald-500' },
                  { label: 'Medium (40–69%)', min: 0.4, max: 0.7,  color: 'bg-amber-500'  },
                  { label: 'Low (<40%)',       min: 0,   max: 0.4,  color: 'bg-red-400'    },
                ].map(({ label, min, max, color }) => {
                  const count = tasks.filter(
                    t => t.confidence != null && t.confidence >= min && t.confidence < max
                  ).length
                  const pct = tasks.length ? (count / tasks.length) * 100 : 0
                  return (
                    <div key={label} className="flex items-center gap-3">
                      <span className="w-32 shrink-0 text-xs text-slate-500">{label}</span>
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={clsx('h-full rounded-full transition-all', color)}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      <span className="w-6 text-right text-xs tabular-nums text-slate-500">{count}</span>
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Modals */}
      {showSpeakerModal && (
        <SpeakerMappingModal
          meetingId={id!}
          onClose={() => setShowSpeakerModal(false)}
          onSuccess={() => {
            setShowSpeakerModal(false)
            queryClient.invalidateQueries({ queryKey: ['meeting', id] })
          }}
        />
      )}

      {editingTask && (
        <TaskEditModal
          task={editingTask}
          meetingId={id!}
          attendees={attendees}
          onClose={() => setEditingTask(null)}
        />
      )}
    </div>
  )
}

// ── Sub-components ─────────────────────────────────────────────────────────────

const PRIORITY_STYLES = {
  High:   { bg: 'bg-red-50',    text: 'text-red-700',    ring: 'ring-red-200',    dot: 'bg-red-500'    },
  Medium: { bg: 'bg-amber-50',  text: 'text-amber-700',  ring: 'ring-amber-200',  dot: 'bg-amber-500'  },
  Low:    { bg: 'bg-slate-50',  text: 'text-slate-600',  ring: 'ring-slate-200',  dot: 'bg-slate-400'  },
}

function PriorityBadge({ priority }: { priority: string | null }) {
  if (!priority) return <span className="text-slate-300">—</span>
  const s = PRIORITY_STYLES[priority as keyof typeof PRIORITY_STYLES] ?? PRIORITY_STYLES.Low
  return (
    <span className={clsx(
      'inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium ring-1',
      s.bg, s.text, s.ring
    )}>
      <span className={clsx('h-1.5 w-1.5 rounded-full', s.dot)} />
      {priority}
    </span>
  )
}

function ConfidenceBar({ value }: { value: number | null }) {
  if (value === null) return <span className="text-slate-300">—</span>
  const pct   = Math.round(value * 100)
  const color = value >= 0.7 ? 'bg-emerald-500' : value >= 0.4 ? 'bg-amber-500' : 'bg-red-400'
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100">
        <div className={clsx('h-full rounded-full', color)} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs tabular-nums text-slate-500">{pct}%</span>
    </div>
  )
}

function StatRow({ label, value, danger = false }: { label: string; value: number; danger?: boolean }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm text-slate-500">{label}</span>
      <span className={clsx(
        'text-sm font-semibold',
        danger && value > 0 ? 'text-red-500' : 'text-slate-900',
      )}>
        {value}
      </span>
    </div>
  )
}

// ── Inline attendee quick-assign (task table row) ──────────────────────────────

function InlineAssign({
  task,
  attendees,
  meetingId,
  onOpenModal,
}: {
  task: Task
  attendees: Attendee[]
  meetingId: string
  onOpenModal: () => void
}) {
  const [busy, setBusy] = useState(false)

  const handleChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    e.stopPropagation()
    const val = e.target.value
    if (!val) return
    if (val === '__modal__') { onOpenModal(); return }
    setBusy(true)
    try {
      await tasksApi.update(task.task_id, { assignee_email: val })
      queryClient.invalidateQueries({ queryKey: ['tasks', meetingId] })
    } finally {
      setBusy(false)
    }
  }

  // No attendees in meeting → just an "Assign" link that opens the modal
  if (attendees.length === 0) {
    return (
      <button
        onClick={(e) => { e.stopPropagation(); onOpenModal() }}
        className="inline-flex items-center gap-1 rounded-md border border-dashed border-slate-300 px-2 py-0.5 text-xs text-slate-400 hover:border-brand-400 hover:text-brand-600 transition-colors"
      >
        + Add attendee
      </button>
    )
  }

  return (
    <select
      defaultValue=""
      disabled={busy}
      onClick={(e) => e.stopPropagation()}
      onChange={handleChange}
      className="w-full rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-600 shadow-sm focus:border-brand-400 focus:outline-none focus:ring-1 focus:ring-brand-400 disabled:opacity-50"
    >
      <option value="" disabled>Assign to…</option>
      {attendees.map((a) => (
        <option key={a.attendance_id} value={a.email}>
          {a.name ? `${a.name} · ${a.email}` : a.email}
        </option>
      ))}
      <option disabled>──────────</option>
      <option value="__modal__">✏ Enter email manually…</option>
    </select>
  )
}

function formatSeconds(s: number): string {
  const m   = Math.floor(s / 60)
  const sec = Math.floor(s % 60)
  return `${m}:${sec.toString().padStart(2, '0')}`
}

function ArrowLeftIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M10.5 19.5L3 12m0 0l7.5-7.5M3 12h18" />
    </svg>
  )
}

function WarningIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
    </svg>
  )
}

function CheckCircleIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  )
}
