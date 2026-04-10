import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { meetingsApi } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { formatDistanceToNow, format } from 'date-fns'
import type { BadgeVariant, MeetingStatus } from '@/types'
import { clsx } from 'clsx'

const STATUS_BADGE: Record<MeetingStatus, BadgeVariant> = {
  pending:               'default',
  processing:            'info',
  needs_speaker_mapping: 'warning',
  needs_review:          'purple',
  needs_confirmation:    'warning',
  active:                'success',
  completed:             'success',
  processing_failed:     'danger',
  cancelled:             'default',
}

const STATUS_LABEL: Record<MeetingStatus, string> = {
  pending:               'Pending',
  processing:            'Processing',
  needs_speaker_mapping: 'Map Speakers',
  needs_review:          'Needs Review',
  needs_confirmation:    'Needs Confirmation',
  active:                'Active',
  completed:             'Completed',
  processing_failed:     'Failed',
  cancelled:             'Cancelled',
}

interface MeetingRow {
  meeting_id: string
  title:      string
  status:     MeetingStatus
  created_at: string
}

export function DashboardPage() {
  const user     = useAuthStore((s) => s.user)
  const navigate = useNavigate()
  const firstName = user?.name.split(' ')[0] ?? 'there'
  const today = format(new Date(), 'EEEE, MMMM d')

  const { data, isLoading } = useQuery({
    queryKey: ['meetings', 'list'],
    queryFn:  () => meetingsApi.list(1, 50),
    select:   (res) => res.data,
  })

  const meetings: MeetingRow[] = data?.items ?? []
  const total    = data?.total ?? 0

  // derive stats from fetched items
  const stats = {
    total,
    processing: meetings.filter((m) => m.status === 'processing').length,
    review:     meetings.filter((m) => m.status === 'needs_review' || m.status === 'needs_speaker_mapping').length,
    active:     meetings.filter((m) => m.status === 'active').length,
    completed:  meetings.filter((m) => m.status === 'completed').length,
  }

  const recent = meetings.slice(0, 8)

  return (
    <div className="min-h-full p-8">
      {/* ── Header ──────────────────────────────────────────────────────── */}
      <div className="mb-8 flex items-start justify-between">
        <div>
          <p className="text-sm text-slate-500">{today}</p>
          <h1 className="mt-0.5 text-2xl font-bold text-slate-900">
            Good day, {firstName} 👋
          </h1>
        </div>
        <Button onClick={() => navigate('/meetings/new')} size="md">
          <PlusIcon className="h-4 w-4" />
          New Meeting
        </Button>
      </div>

      {/* ── Stats row ───────────────────────────────────────────────────── */}
      <div className="mb-8 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatCard label="Total Meetings"  value={stats.total}     color="text-slate-900" />
        <StatCard label="In Review"       value={stats.review}    color="text-violet-600" />
        <StatCard label="Active"          value={stats.active}    color="text-emerald-600" />
        <StatCard label="Completed"       value={stats.completed} color="text-slate-500" />
      </div>

      {/* ── Recent meetings ─────────────────────────────────────────────── */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-card">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <h2 className="text-sm font-semibold text-slate-900">Recent Meetings</h2>
          <button
            onClick={() => navigate('/meetings')}
            className="text-xs font-medium text-brand-600 hover:text-brand-700 hover:underline"
          >
            View all →
          </button>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-14">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
          </div>
        ) : recent.length === 0 ? (
          <EmptyMeetings onNew={() => navigate('/meetings/new')} />
        ) : (
          <ul className="divide-y divide-slate-50">
            {recent.map((m) => (
              <li key={m.meeting_id}>
                <button
                  onClick={() => navigate(`/meetings/${m.meeting_id}`)}
                  className="flex w-full items-center gap-4 px-6 py-3.5 text-left transition-colors hover:bg-slate-50"
                >
                  <MeetingAvatar title={m.title} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">{m.title}</p>
                    <p className="mt-0.5 text-xs text-slate-400">
                      {formatDistanceToNow(new Date(m.created_at), { addSuffix: true })}
                    </p>
                  </div>
                  <Badge variant={STATUS_BADGE[m.status] ?? 'default'} dot>
                    {STATUS_LABEL[m.status] ?? m.status}
                  </Badge>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function StatCard({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-card">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className={clsx('mt-1.5 text-3xl font-bold', color)}>{value}</p>
    </div>
  )
}

function MeetingAvatar({ title }: { title: string }) {
  const letters = title
    .split(' ')
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase()
  return (
    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-xs font-bold text-slate-600">
      {letters}
    </div>
  )
}

function EmptyMeetings({ onNew }: { onNew: () => void }) {
  return (
    <div className="flex flex-col items-center py-14 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100">
        <CalendarIcon className="h-7 w-7 text-slate-400" />
      </div>
      <p className="text-sm font-medium text-slate-700">No meetings yet</p>
      <p className="mt-1 text-xs text-slate-400">Upload a recording to get started</p>
      <Button variant="secondary" size="sm" className="mt-4" onClick={onNew}>
        Create your first meeting
      </Button>
    </div>
  )
}

function PlusIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
    </svg>
  )
}

function CalendarIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <rect x="3" y="4" width="18" height="18" rx="2" />
      <line x1="16" y1="2" x2="16" y2="6" />
      <line x1="8" y1="2" x2="8" y2="6" />
      <line x1="3" y1="10" x2="21" y2="10" />
    </svg>
  )
}
