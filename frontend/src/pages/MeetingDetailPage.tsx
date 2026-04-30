import { useState, useRef, useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ArrowLeft, Info, Mail,
  Sparkles, AlertCircle, Pencil, X, FileText,
} from 'lucide-react'
import { meetingsApi, tasksApi } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import { useStatusPoller } from '@/hooks/useStatusPoller'
import { useTasks, useApproveAllTasks } from '@/hooks/useTasks'
import { MeetingStatusStepper } from '@/components/MeetingStatusStepper'
import { SpeakerMappingModal } from '@/components/SpeakerMappingModal'
import { TaskEditModal } from '@/components/TaskEditModal'
import { AttendeesPanel } from '@/components/AttendeesPanel'
import { DispatchModal, type DispatchOptions } from '@/components/DispatchModal'
import { AutoNotificationToast } from '@/components/ui/notification-toast'
import { useNotifications } from '@/hooks/useNotifications'
import { clsx } from 'clsx'
import type { Attendee, Meeting, MeetingInsights, Task, TaskStatus } from '@/types'

// ── Task table (shared by action items + follow-ups sections) ─────────────────

function TaskTable({
  rows,
  emptyMsg,
  attendees,
  meetingId,
  onEdit,
}: {
  rows: Task[]
  emptyMsg: string
  attendees: Attendee[]
  meetingId: string
  onEdit: (task: Task) => void
}) {
  if (rows.length === 0) {
    return (
      <div className="flex flex-col items-center py-10 text-center">
        <AlertCircle size={22} className="mb-2 text-gray-200" />
        <p className="text-xs text-gray-400">{emptyMsg}</p>
      </div>
    )
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-gray-50 bg-gray-50/60">
            <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Description</th>
            <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Assignee</th>
            <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400 hidden md:table-cell">Due</th>
            <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400 hidden lg:table-cell">Priority</th>
            <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400 hidden lg:table-cell">Confidence</th>
            <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Status</th>
            <th className="px-6 py-3" />
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-50">
          {rows.map((task, idx) => {
            const statusMeta = TASK_STATUS_META[task.status] ?? TASK_STATUS_META.pending_approval
            return (
              <motion.tr
                key={task.task_id}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: idx * 0.03 }}
                className="group cursor-pointer transition-colors hover:bg-gray-50/60"
                onClick={() => onEdit(task)}
              >
                <td className="px-6 py-4 max-w-xs">
                  <p className="font-medium text-gray-900 line-clamp-2 group-hover:text-brand-700 transition-colors text-sm">
                    {task.description}
                  </p>
                  {task.is_overdue && (
                    <span className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-red-500">
                      <span className="h-1.5 w-1.5 rounded-full bg-red-500" />
                      Overdue
                    </span>
                  )}
                  {task.status === 'done_pending_review' && task.proof_text && (
                    <p className="mt-1 text-xs text-violet-600 line-clamp-1">
                      Proof: {task.proof_text}
                    </p>
                  )}
                </td>
                <td className="px-6 py-4 max-w-[180px]">
                  {task.assignee_email ? (
                    <span className="truncate block text-xs text-gray-600 font-medium">
                      {task.assignee_email}
                    </span>
                  ) : (
                    <InlineAssign
                      task={task}
                      attendees={attendees}
                      meetingId={meetingId}
                      onOpenModal={() => onEdit(task)}
                    />
                  )}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-xs text-gray-500 hidden md:table-cell">
                  {task.due_date ?? <span className="text-gray-200">—</span>}
                </td>
                <td className="px-6 py-4 hidden lg:table-cell">
                  <PriorityBadge priority={task.priority} />
                </td>
                <td className="px-6 py-4 hidden lg:table-cell">
                  <ConfidenceBar value={task.confidence} />
                </td>
                <td className="px-6 py-4">
                  <span className={clsx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium', statusMeta.badge)}>
                    <span className={clsx('h-1.5 w-1.5 rounded-full', statusMeta.dot)} />
                    {statusMeta.label}
                  </span>
                </td>
                <td className="px-6 py-4 text-right">
                  <Pencil size={13} className="ml-auto text-slate-300 group-hover:text-brand-500 transition-colors" />
                </td>
              </motion.tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

// ── Status → badge mapping ─────────────────────────────────────────────────────

const TASK_STATUS_META: Record<TaskStatus, { label: string; badge: string; dot: string }> = {
  pending_approval:    { label: 'Pending Approval',    badge: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',     dot: 'bg-amber-400' },
  needs_confirmation:  { label: 'Needs Confirmation',  badge: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',     dot: 'bg-amber-400' },
  approved:            { label: 'Approved',            badge: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200', dot: 'bg-emerald-400' },
  active:              { label: 'Active',              badge: 'bg-sky-50 text-sky-700 ring-1 ring-sky-200',           dot: 'bg-sky-400' },
  done:                { label: 'Done',                badge: 'bg-blue-50 text-blue-700 ring-1 ring-blue-200',        dot: 'bg-blue-400' },
  done_pending_review: { label: 'Proof Submitted',     badge: 'bg-violet-50 text-violet-700 ring-1 ring-violet-200',  dot: 'bg-violet-400' },
  blocked:             { label: 'Blocked',             badge: 'bg-red-50 text-red-700 ring-1 ring-red-200',           dot: 'bg-red-400' },
  cancelled:           { label: 'Cancelled',           badge: 'bg-gray-100 text-gray-500',                            dot: 'bg-gray-300' },
}

const PRIORITY_META = {
  High:   { badge: 'bg-red-50 text-red-700 ring-1 ring-red-200',    dot: 'bg-red-500'    },
  Medium: { badge: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200', dot: 'bg-amber-500'  },
  Low:    { badge: 'bg-gray-100 text-gray-500',                       dot: 'bg-gray-400'  },
}

type Tab = 'overview' | 'tasks' | 'summary'

// ── Helpers ────────────────────────────────────────────────────────────────────

function PriorityBadge({ priority }: { priority: string | null }) {
  if (!priority) return <span className="text-gray-400">—</span>
  const s = PRIORITY_META[priority as keyof typeof PRIORITY_META] ?? PRIORITY_META.Low
  return (
    <span className={clsx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium', s.badge)}>
      <span className={clsx('h-1.5 w-1.5 rounded-full', s.dot)} />
      {priority}
    </span>
  )
}

function ConfidenceBar({ value }: { value: number | null }) {
  if (value === null) return <span className="text-gray-400">—</span>
  const pct   = Math.round(value * 100)
  const color = value >= 0.7 ? 'bg-emerald-500' : value >= 0.4 ? 'bg-amber-500' : 'bg-red-400'
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-gray-100">
        <div className={clsx('h-full rounded-full transition-all duration-500', color)} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs tabular-nums text-gray-500">{pct}%</span>
    </div>
  )
}


// ── Stats card ────────────────────────────────────────────────────────────────

const CIRC = 2 * Math.PI * 34

function StatsCard({ tasks, meeting }: { tasks: Task[]; meeting: Meeting }) {
  const [mounted, setMounted] = useState(false)
  useEffect(() => { const t = setTimeout(() => setMounted(true), 300); return () => clearTimeout(t) }, [])

  const doneCount    = tasks.filter((t) => t.status === 'done').length
  const pendingCount = tasks.filter((t) => t.status === 'pending_approval').length
  const blockedCount = tasks.filter((t) => t.status === 'blocked' || t.is_overdue).length
  const completionPct = tasks.length > 0 ? Math.round((doneCount / tasks.length) * 100) : 0
  const offset = CIRC - (CIRC * (mounted ? completionPct : 0) / 100)

  const confBands = [
    { label: 'High ≥70%',   min: 0.7, max: 1.01, color: '#10B981' },
    { label: 'Medium 40%+', min: 0.4, max: 0.7,  color: '#F59E0B' },
    { label: 'Low <40%',    min: 0,   max: 0.4,  color: '#EF4444' },
  ]

  return (
    <div style={{
      background: 'white', borderRadius: 16,
      border: '1px solid #E2E8F0',
      boxShadow: '0 1px 4px rgba(0,0,0,0.04)', overflow: 'hidden',
    }}>
      {/* Header */}
      <div style={{
        padding: '20px 24px 16px', display: 'flex',
        alignItems: 'center', justifyContent: 'space-between',
        borderBottom: '1px solid #F1F5F9',
      }}>
        <span style={{ fontWeight: 700, fontSize: 15, color: '#1E293B' }}>Meeting Stats</span>
        <span style={{ fontSize: 11, color: '#64748B', fontWeight: 500 }}>
          {meeting.title} · Today
        </span>
      </div>

      <div style={{ padding: '20px 24px' }}>
        {/* Ring chart */}
        <div style={{
          display: 'flex', alignItems: 'center', gap: 20,
          marginBottom: 20, padding: 16, background: '#F1F5F9', borderRadius: 12,
        }}>
          <div style={{ position: 'relative', width: 80, height: 80, flexShrink: 0 }}>
            <svg style={{ transform: 'rotate(-90deg)' }} width="80" height="80" viewBox="0 0 80 80">
              <defs>
                <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#2563EB" />
                  <stop offset="100%" stopColor="#10B981" />
                </linearGradient>
              </defs>
              <circle cx="40" cy="40" r="34" fill="none" stroke="#DBEAFE" strokeWidth="8" />
              <circle
                cx="40" cy="40" r="34" fill="none"
                stroke="url(#ringGrad)" strokeWidth="8" strokeLinecap="round"
                strokeDasharray={CIRC}
                strokeDashoffset={offset}
                style={{ transition: 'stroke-dashoffset 1.5s cubic-bezier(0.4,0,0.2,1)' }}
              />
            </svg>
            <div style={{
              position: 'absolute', inset: 0,
              display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
            }}>
              <span style={{ fontWeight: 700, fontSize: 18, lineHeight: 1, color: '#1E293B' }}>{completionPct}%</span>
              <span style={{ fontSize: 9, color: '#64748B', fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.04em' }}>done</span>
            </div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 600, fontSize: 13, color: '#1E293B', marginBottom: 8 }}>Task Progress</div>
            {[
              { label: 'Total tasks', val: tasks.length, color: '#1E293B' },
              { label: 'Completed',   val: doneCount,    color: '#10B981' },
              { label: 'Remaining',   val: tasks.length - doneCount, color: '#64748B' },
            ].map(({ label, val, color }) => (
              <div key={label} style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: '#64748B', marginBottom: 4 }}>
                <span>{label}</span>
                <strong style={{ color, fontWeight: 600 }}>{val}</strong>
              </div>
            ))}
          </div>
        </div>

        {/* Metric tiles */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 20 }}>
          {[
            { label: 'Total tasks',    val: tasks.length, color: '#2563EB',  bar: '#2563EB' },
            { label: 'Done',           val: doneCount,    color: '#10B981',  bar: '#10B981' },
            { label: 'Pending review', val: pendingCount, color: '#F59E0B',  bar: '#F59E0B' },
            { label: 'Blocked/Overdue',val: blockedCount, color: '#EF4444',  bar: '#EF4444' },
          ].map(({ label, val, color, bar }) => (
            <div key={label} style={{
              background: '#F1F5F9', borderRadius: 12, padding: '12px 14px',
              position: 'relative', overflow: 'hidden',
            }}>
              <div style={{
                position: 'absolute', top: 0, left: 0, right: 0, height: 3,
                background: bar, borderRadius: '12px 12px 0 0',
              }} />
              <div style={{ fontWeight: 700, fontSize: 28, lineHeight: 1, color }}>{val}</div>
              <div style={{ fontSize: 11, color: '#64748B', marginTop: 4, fontWeight: 500 }}>{label}</div>
            </div>
          ))}
        </div>

        {/* Confidence distribution */}
        {tasks.length > 0 && (
          <div>
            <div style={{
              fontSize: 11, fontWeight: 600, textTransform: 'uppercase',
              letterSpacing: '0.08em', color: '#94A3B8', marginBottom: 12,
            }}>
              Confidence Distribution
            </div>
            {confBands.map(({ label, min, max, color }, i) => {
              const count = tasks.filter((t) => t.confidence != null && t.confidence >= min && t.confidence < max).length
              const pct   = tasks.length ? (count / tasks.length) * 100 : 0
              return (
                <div key={label} style={{ marginBottom: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12, marginBottom: 5 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 500, color: '#1E293B' }}>
                      <div style={{ width: 7, height: 7, borderRadius: '50%', background: color, flexShrink: 0 }} />
                      {label}
                    </div>
                    <strong style={{ color, fontSize: 13, fontWeight: 700 }}>{count}</strong>
                  </div>
                  <div style={{ height: 6, background: '#E2E8F0', borderRadius: 99, overflow: 'hidden' }}>
                    <div style={{
                      height: '100%', background: color, borderRadius: 99,
                      width: mounted ? `${pct}%` : '0%',
                      transition: `width 1.5s cubic-bezier(0.4,0,0.2,1) ${i * 0.15}s`,
                    }} />
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}

// ── Inline attendee quick-assign ───────────────────────────────────────────────

function InlineAssign({
  task, attendees, meetingId, onOpenModal,
}: {
  task: Task; attendees: Attendee[]; meetingId: string; onOpenModal: () => void;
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
    } finally { setBusy(false) }
  }

  if (attendees.length === 0) {
    return (
      <button
        onClick={(e) => { e.stopPropagation(); onOpenModal() }}
        className="inline-flex items-center gap-1 rounded-lg border border-dashed border-gray-200 px-2.5 py-1 text-xs text-gray-400 hover:border-brand-400 hover:text-brand-600 transition-colors"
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
      className="w-full rounded-lg border border-gray-200 bg-white px-2 py-1 text-xs text-gray-600 focus:border-brand-400 focus:outline-none focus:ring-1 focus:ring-brand-400 disabled:opacity-50"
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

// ── Main page ──────────────────────────────────────────────────────────────────

export function MeetingDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('overview')
  const [showSpeakerModal, setShowSpeakerModal] = useState(false)
  const [editingTask, setEditingTask] = useState<Task | null>(null)
  const [showDispatchModal, setShowDispatchModal] = useState(false)
  const [showReport, setShowReport] = useState(false)
  const [reportHtml, setReportHtml] = useState<string | null>(null)
  const [reportLoading, setReportLoading] = useState(false)
  const [reportError, setReportError] = useState('')
  const tabsRef = useRef<HTMLDivElement>(null)
  const { notifications, push, dismiss } = useNotifications()
  const reviewAlertFiredRef = useRef(false)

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
    mutationFn: (options: DispatchOptions) => meetingsApi.dispatch(id!, options),
    onSuccess: () => {
      setShowDispatchModal(false)
      queryClient.invalidateQueries({ queryKey: ['meeting', id] })
      queryClient.invalidateQueries({ queryKey: ['tasks', id] })
      push('email', 'Emails sent successfully', 'Check your inbox — emails have been dispatched to all assignees.')
    },
  })

  const showReviewAlertCalc = liveStatus === 'needs_review' || liveStatus === 'needs_confirmation'
  useEffect(() => {
    if (showReviewAlertCalc && tasks.length > 0 && !reviewAlertFiredRef.current) {
      reviewAlertFiredRef.current = true
      push(
        'success',
        `AI extracted ${tasks.length} action item${tasks.length !== 1 ? 's' : ''}`,
        'Review and approve tasks below, then send emails to assignees.',
      )
    }
  }, [showReviewAlertCalc, tasks.length, push])

  if (isLoading || !meeting) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="h-7 w-7 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      </div>
    )
  }

  const pendingCount    = tasks.filter((t) => t.status === 'pending_approval').length
  const showSpeakerAlert = liveStatus === 'needs_speaker_mapping'
  const showReviewAlert  = showReviewAlertCalc
  const showSendEmails   = ['needs_review', 'active', 'completed', 'needs_confirmation'].includes(liveStatus)

  const tabs: { id: Tab; label: string; count?: number }[] = [
    { id: 'overview', label: 'Overview' },
    { id: 'tasks',    label: 'Tasks', count: tasks.length || undefined },
    { id: 'summary',  label: 'Summary' },
  ]

  return (
    <div className="min-h-full p-8 max-w-6xl mx-auto">
      {/* ── Back ────────────────────────────────────────────────────────────── */}
      <button
        onClick={() => navigate('/meetings')}
        className="mb-5 flex items-center gap-1.5 text-sm text-gray-400 hover:text-gray-700 transition-colors"
      >
        <ArrowLeft size={14} />
        Meetings
      </button>

      {/* ── Title row ────────────────────────────────────────────────────────── */}
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}>
          <h1 className="text-2xl font-bold text-gray-900">{meeting.title}</h1>
          {meeting.meeting_confidence_score != null && (
            <p className="mt-1 flex items-center gap-1.5 text-xs text-gray-400">
              <Info size={11} className="text-gray-400" />
              Avg. confidence:{' '}
              <span className="font-semibold text-gray-600">
                {Math.round(Number(meeting.meeting_confidence_score) * 100)}%
              </span>
            </p>
          )}
        </motion.div>

        <div className="flex flex-wrap gap-2">
          {liveStatus === 'processing' && (
            <button
              onClick={() => cancelMutation.mutate()}
              disabled={cancelMutation.isPending}
              className="rounded-xl border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 active:scale-95 disabled:opacity-50 transition-all"
            >
              {cancelMutation.isPending ? 'Stopping…' : 'Stop Processing'}
            </button>
          )}
          {showSpeakerAlert && (
            <button
              onClick={() => setShowSpeakerModal(true)}
              className="rounded-xl bg-amber-500 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-600 active:scale-95 transition-all"
            >
              Map Speakers
            </button>
          )}
          {showReviewAlert && (
            <button
              onClick={() => approveAllMutation.mutate(0.6)}
              disabled={approveAllMutation.isPending}
              className="rounded-xl border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 active:scale-95 disabled:opacity-50 transition-all"
            >
              {approveAllMutation.isPending ? 'Approving…' : `Approve All (${pendingCount})`}
            </button>
          )}
          {showSendEmails && (
            <button
              onClick={() => setShowDispatchModal(true)}
              disabled={dispatchMutation.isPending}
              className="group inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-brand-700 active:scale-95 disabled:opacity-50 transition-all"
            >
              <Mail size={14} />
              {dispatchMutation.isPending ? 'Sending…' : 'Send Emails'}
            </button>
          )}
        </div>
      </div>


      {/* ── Tab Navigation ───────────────────────────────────────────────────── */}
      <div ref={tabsRef} className="relative mb-6 flex border-b border-gray-100">
        {tabs.map(({ id: tid, label, count }) => (
          <button
            key={tid}
            onClick={() => setTab(tid)}
            className={clsx(
              'relative px-5 py-3 text-sm font-medium transition-colors',
              tab === tid ? 'text-brand-700' : 'text-gray-400 hover:text-gray-700',
            )}
          >
            {label}
            {count != null && (
              <span className={clsx(
                'ml-1.5 rounded-full px-1.5 py-0.5 text-[10px] font-bold',
                tab === tid ? 'bg-brand-100 text-brand-700' : 'bg-gray-100 text-gray-500'
              )}>
                {count}
              </span>
            )}
            {tab === tid && (
              <motion.div
                layoutId="tab-indicator"
                className="absolute bottom-0 left-0 right-0 h-0.5 rounded-full bg-brand-600"
                transition={{ type: 'spring', stiffness: 400, damping: 40 }}
              />
            )}
          </button>
        ))}
      </div>

      {/* ── Tab content ──────────────────────────────────────────────────────── */}
      <AnimatePresence mode="wait">
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
        >

          {/* ══ OVERVIEW ══════════════════════════════════════════════════════ */}
          {tab === 'overview' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                {/* Pipeline stepper */}
                <MeetingStatusStepper
                  status={liveStatus}
                  progressPercentage={progressPercentage}
                  attendees={attendees}
                  onReviewTasks={() => setTab('tasks')}
                  onSendEmails={() => setShowDispatchModal(true)}
                  onMapSpeakers={() => setShowSpeakerModal(true)}
                />

                {/* Stats card */}
                <StatsCard tasks={tasks} meeting={meeting} />
              </div>

              {/* Attendees */}
              <AttendeesPanel meetingId={id!} attendees={attendees} />
            </div>
          )}

          {/* ══ TASKS ═════════════════════════════════════════════════════════ */}
          {tab === 'tasks' && (
            <div className="space-y-6">
              {/* ── Action Items ── */}
              <div className="overflow-hidden rounded-2xl border border-gray-100 bg-white shadow-card">
                <div className="flex items-center border-b border-gray-50 px-6 py-4">
                  <h3 className="text-sm font-bold text-gray-900">
                    Action Items
                    {tasks.filter((t) => t.task_type === 'task').length > 0 && (
                      <span className="ml-2 rounded-full bg-gray-100 px-2 py-0.5 text-xs font-semibold text-gray-500">
                        {tasks.filter((t) => t.task_type === 'task').length}
                      </span>
                    )}
                  </h3>
                </div>
                {tasks.length === 0 ? (
                  <div className="flex flex-col items-center py-20 text-center">
                    <AlertCircle size={28} className="mb-3 text-gray-200" />
                    <p className="text-sm font-semibold text-gray-600">No tasks extracted yet</p>
                    <p className="mt-1 text-xs text-gray-400">
                      {['processing', 'pending'].includes(liveStatus)
                        ? 'Tasks will appear here once AI extraction completes.'
                        : 'No action items were found in this meeting.'}
                    </p>
                  </div>
                ) : (
                  <TaskTable
                    rows={tasks.filter((t) => t.task_type === 'task')}
                    emptyMsg="No action items in this meeting."
                    attendees={attendees}
                    meetingId={id!}
                    onEdit={setEditingTask}
                  />
                )}
              </div>

              {/* ── Follow-ups ── */}
              <div className="overflow-hidden rounded-2xl border border-violet-100 bg-white shadow-card">
                <div className="border-b border-violet-50 px-6 py-4">
                  <h3 className="text-sm font-bold text-gray-900">
                    Follow-ups
                    {tasks.filter((t) => t.task_type === 'follow_up').length > 0 && (
                      <span className="ml-2 rounded-full bg-violet-50 px-2 py-0.5 text-xs font-semibold text-violet-600">
                        {tasks.filter((t) => t.task_type === 'follow_up').length}
                      </span>
                    )}
                  </h3>
                  <p className="mt-0.5 text-xs text-gray-400">
                    Set a deadline when approving — the assignee will receive reminders.
                  </p>
                </div>
                <TaskTable
                  rows={tasks.filter((t) => t.task_type === 'follow_up')}
                  emptyMsg="No follow-up items extracted from this meeting."
                  attendees={attendees}
                  meetingId={id!}
                  onEdit={setEditingTask}
                />
              </div>
            </div>
          )}

          {/* ══ SUMMARY ═══════════════════════════════════════════════════════ */}
          {tab === 'summary' && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2 space-y-5">
                {/* AI Summary + Generate Report button */}
                <div className="rounded-2xl border border-gray-100 bg-white p-6 shadow-card">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Sparkles size={16} className="text-brand-500" />
                      <h3 className="text-sm font-bold text-gray-900">AI Summary</h3>
                    </div>
                    {summaryData?.content && (
                      <button
                        onClick={async () => {
                          if (reportHtml) { setShowReport(true); return }
                          setReportLoading(true)
                          setReportError('')
                          try {
                            const res = await meetingsApi.getReport(id!)
                            setReportHtml(res.data.html)
                            setShowReport(true)
                          } catch {
                            setReportError('Failed to generate report. Please try again.')
                          } finally {
                            setReportLoading(false)
                          }
                        }}
                        disabled={reportLoading}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-700 hover:bg-brand-100 active:scale-95 disabled:opacity-50 transition-all"
                      >
                        {reportLoading ? (
                          <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-brand-400 border-t-transparent" />
                        ) : (
                          <FileText size={13} />
                        )}
                        {reportLoading ? 'Generating…' : 'Full Report'}
                      </button>
                    )}
                  </div>
                  {summaryData?.content ? (
                    <p className="text-sm leading-relaxed text-gray-600">{summaryData.content}</p>
                  ) : (
                    <p className="text-sm italic text-gray-400">
                      {['processing', 'pending', 'needs_speaker_mapping'].includes(liveStatus)
                        ? 'Summary will be generated once processing completes.'
                        : 'No summary available for this meeting.'}
                    </p>
                  )}
                  {reportError && (
                    <p className="mt-3 text-xs text-red-500">{reportError}</p>
                  )}
                </div>

                {/* Key Decisions */}
                {insights && insights.decisions.length > 0 && (
                  <div className="rounded-2xl border border-gray-100 bg-white p-6 shadow-card">
                    <h3 className="mb-4 text-sm font-bold text-gray-900">Key Decisions</h3>
                    <div className="space-y-3">
                      {insights.decisions.map((d, i) => (
                        <div key={i} className="rounded-xl border-l-[3px] border-brand-400 bg-brand-50/50 px-4 py-3">
                          <p className="text-sm font-semibold text-gray-900">{d.decision}</p>
                          {d.context && (
                            <p className="mt-1 text-xs text-gray-500">{d.context}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Risks */}
                {insights && insights.risks_or_gaps.length > 0 && (
                  <div className="rounded-2xl border border-gray-100 bg-white p-6 shadow-card">
                    <h3 className="mb-4 text-sm font-bold text-gray-900">Risks & Gaps</h3>
                    <div className="space-y-3">
                      {insights.risks_or_gaps.map((r, i) => (
                        <div key={i} className="rounded-xl border-l-[3px] border-red-400 bg-red-50/50 px-4 py-3">
                          <p className="text-sm font-semibold text-red-900">{r.issue}</p>
                          {r.impact && (
                            <p className="mt-1 text-xs text-red-500">Impact: {r.impact}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Sidebar: Task Breakdown */}
              <div className="space-y-5">
                <div className="rounded-2xl border border-gray-100 bg-white p-6 shadow-card">
                  <h3 className="mb-4 text-sm font-bold text-gray-900">Task Breakdown</h3>
                  <div className="grid grid-cols-2 gap-3">
                    {[
                      { label: 'Total',    count: tasks.length,                                                           color: 'text-gray-900' },
                      { label: 'Approved', count: tasks.filter((t) => ['approved', 'active'].includes(t.status)).length,  color: 'text-emerald-600' },
                      { label: 'Done',     count: tasks.filter((t) => t.status === 'done').length,                        color: 'text-brand-600' },
                      { label: 'Blocked',  count: tasks.filter((t) => t.status === 'blocked').length,                     color: 'text-red-500' },
                      { label: 'Overdue',  count: tasks.filter((t) => t.is_overdue).length,                               color: 'text-red-500' },
                      { label: 'Pending',  count: pendingCount,                                                            color: 'text-amber-600' },
                    ].map(({ label, count, color }) => (
                      <div key={label} className="rounded-xl bg-gray-50 p-4 text-center">
                        <p className={clsx('text-2xl font-bold', color)}>{count}</p>
                        <p className="mt-0.5 text-xs text-gray-400">{label}</p>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Next Steps */}
                {showSendEmails && (
                  <div className="rounded-2xl border border-gray-100 bg-white p-6 shadow-card">
                    <h3 className="mb-4 text-sm font-bold text-gray-900">Next Steps</h3>
                    <ol className="space-y-3">
                      {[
                        pendingCount > 0 && `Review and approve ${pendingCount} pending task${pendingCount !== 1 ? 's' : ''}`,
                        'Assign any unassigned tasks to team members',
                        'Send task emails to all assignees',
                        'Monitor task completion in the Tasks tab',
                      ].filter(Boolean).map((step, i) => (
                        <li key={i} className="flex items-start gap-2.5 text-xs text-gray-600">
                          <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-brand-100 text-[10px] font-bold text-brand-700 mt-0.5">
                            {i + 1}
                          </span>
                          {step}
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
              </div>
            </div>
          )}

        </motion.div>
      </AnimatePresence>

      {/* ── Report modal ─────────────────────────────────────────────────────── */}
      {showReport && reportHtml && (
        <div className="fixed inset-0 z-50 flex flex-col bg-gray-950/80 backdrop-blur-sm">
          {/* Toolbar */}
          <div className="flex shrink-0 items-center justify-between border-b border-slate-200 bg-white px-5 py-3">
            <div className="flex items-center gap-2.5">
              <FileText size={15} className="text-brand-500" />
              <span className="text-sm font-semibold text-slate-900">{meeting.title} — Full Report</span>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => {
                  const blob = new Blob([reportHtml], { type: 'text/html' })
                  const url  = URL.createObjectURL(blob)
                  const a    = document.createElement('a')
                  a.href     = url
                  a.download = `${meeting.title.replace(/\s+/g, '_')}_report.html`
                  a.click()
                  URL.revokeObjectURL(url)
                }}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 transition-colors"
              >
                Download HTML
              </button>
              <button
                onClick={() => setShowReport(false)}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors"
              >
                <X size={16} />
              </button>
            </div>
          </div>
          {/* Report iframe */}
          <iframe
            srcDoc={reportHtml}
            className="flex-1 w-full border-0 bg-white"
            title="Meeting Report"
            sandbox=""
          />
        </div>
      )}

      {/* ── Modals ───────────────────────────────────────────────────────────── */}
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

      <DispatchModal
        isOpen={showDispatchModal}
        onClose={() => setShowDispatchModal(false)}
        onDispatch={(options) => dispatchMutation.mutate(options)}
        isPending={dispatchMutation.isPending}
      />

      <AutoNotificationToast notifications={notifications} onDismiss={dismiss} />
    </div>
  )
}
