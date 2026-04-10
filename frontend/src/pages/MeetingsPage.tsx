import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { formatDistanceToNow } from 'date-fns'
import { meetingsApi } from '@/lib/api'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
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

export function MeetingsPage() {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const PAGE_SIZE = 20

  const { data, isLoading, isFetching } = useQuery({
    queryKey: ['meetings', 'list', page],
    queryFn:  () => meetingsApi.list(page, PAGE_SIZE),
    select:   (res) => res.data,
  })

  const meetings: MeetingRow[] = data?.items ?? []
  const total      = data?.total ?? 0
  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <div className="min-h-full p-8">
      {/* ── Header ──────────────────────────────────────────────────────── */}
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Meetings</h1>
          <p className="mt-0.5 text-sm text-slate-500">
            {total} meeting{total !== 1 ? 's' : ''}
          </p>
        </div>
        <Button onClick={() => navigate('/meetings/new')}>
          <PlusIcon className="h-4 w-4" />
          New Meeting
        </Button>
      </div>

      {/* ── Table card ──────────────────────────────────────────────────── */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-card">
        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
          </div>
        ) : meetings.length === 0 ? (
          <EmptyState onNew={() => navigate('/meetings/new')} />
        ) : (
          <>
            {/* Table */}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50/60">
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Meeting</th>
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Status</th>
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">Created</th>
                    <th className="px-6 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {meetings.map((m) => (
                    <tr
                      key={m.meeting_id}
                      className="group cursor-pointer transition-colors hover:bg-slate-50"
                      onClick={() => navigate(`/meetings/${m.meeting_id}`)}
                    >
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <MeetingAvatar title={m.title} />
                          <span className="font-medium text-slate-900 group-hover:text-brand-700 transition-colors">
                            {m.title}
                          </span>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <Badge variant={STATUS_BADGE[m.status] ?? 'default'} dot>
                          {STATUS_LABEL[m.status] ?? m.status}
                        </Badge>
                      </td>
                      <td className="px-6 py-4 text-slate-500">
                        {formatDistanceToNow(new Date(m.created_at), { addSuffix: true })}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <span className="text-xs font-medium text-slate-400 group-hover:text-brand-600 transition-colors">
                          Open →
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between border-t border-slate-100 px-6 py-3">
                <span className="text-xs text-slate-500">
                  Page {page} of {totalPages} · {total} meetings
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page <= 1 || isFetching}
                    onClick={() => setPage((p) => p - 1)}
                  >
                    ← Prev
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page >= totalPages || isFetching}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next →
                  </Button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function MeetingAvatar({ title }: { title: string }) {
  const letters = title
    .split(' ')
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase()

  const colors = [
    'bg-brand-100 text-brand-700',
    'bg-violet-100 text-violet-700',
    'bg-emerald-100 text-emerald-700',
    'bg-amber-100 text-amber-700',
    'bg-rose-100 text-rose-700',
  ]
  const colorIdx = title.charCodeAt(0) % colors.length

  return (
    <div className={clsx('flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-bold', colors[colorIdx])}>
      {letters}
    </div>
  )
}

function EmptyState({ onNew }: { onNew: () => void }) {
  return (
    <div className="flex flex-col items-center py-16 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100">
        <CalendarIcon className="h-7 w-7 text-slate-400" />
      </div>
      <p className="text-sm font-medium text-slate-700">No meetings yet</p>
      <p className="mt-1 text-xs text-slate-400">Upload a recording to extract tasks automatically</p>
      <Button variant="secondary" size="sm" className="mt-5" onClick={onNew}>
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
