import { useState, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import { format, formatDistanceToNow } from 'date-fns'
import {
  Plus, Search, ChevronRight, ChevronLeft, ChevronDown,
  Calendar as CalendarIcon, Filter,
} from 'lucide-react'
import { meetingsApi } from '@/lib/api'
import { clsx } from 'clsx'
import type { MeetingStatus } from '@/types'
import { useSubscription } from '@/hooks/useSubscription'
import { useUpgradeModal } from '@/context/SubscriptionContext'

const STATUS_META: Record<MeetingStatus, { label: string; badge: string; dot: string }> = {
  pending:               { label: 'Pending',       badge: 'bg-gray-100 text-gray-600',          dot: 'bg-gray-400' },
  processing:            { label: 'Processing',    badge: 'bg-sky-50 text-sky-700 ring-1 ring-sky-200',     dot: 'bg-sky-400 animate-pulse' },
  needs_speaker_mapping: { label: 'Map Speakers',  badge: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200', dot: 'bg-amber-400' },
  needs_review:          { label: 'Needs Review',  badge: 'bg-violet-50 text-violet-700 ring-1 ring-violet-200', dot: 'bg-violet-400' },
  needs_confirmation:    { label: 'Review Tasks',  badge: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200', dot: 'bg-amber-400' },
  active:                { label: 'Active',        badge: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200', dot: 'bg-emerald-400' },
  completed:             { label: 'Completed',     badge: 'bg-blue-50 text-blue-700 ring-1 ring-blue-200', dot: 'bg-blue-400' },
  processing_failed:     { label: 'Failed',        badge: 'bg-red-50 text-red-700 ring-1 ring-red-200', dot: 'bg-red-400' },
  cancelled:             { label: 'Cancelled',     badge: 'bg-gray-100 text-gray-500',          dot: 'bg-gray-300' },
}

const STATUS_FILTERS: Array<{ value: string; label: string }> = [
  { value: 'all',                label: 'All statuses' },
  { value: 'needs_review',       label: 'Needs Review' },
  { value: 'needs_confirmation', label: 'Review Tasks' },
  { value: 'active',             label: 'Active' },
  { value: 'completed',          label: 'Completed' },
  { value: 'processing',         label: 'Processing' },
  { value: 'processing_failed',  label: 'Failed' },
]

interface MeetingRow {
  meeting_id: string
  title:      string
  status:     MeetingStatus
  created_at: string
}

function MeetingAvatar({ title, idx }: { title: string; idx: number }) {
  const palettes = [
    'bg-brand-100 text-brand-700',
    'bg-violet-100 text-violet-700',
    'bg-emerald-100 text-emerald-700',
    'bg-amber-100 text-amber-700',
    'bg-rose-100 text-rose-700',
  ]
  const letters = title.split(' ').slice(0, 2).map((w) => w[0]).join('').toUpperCase()
  return (
    <div className={clsx('flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-xs font-bold', palettes[idx % palettes.length])}>
      {letters}
    </div>
  )
}

function SkeletonRow() {
  return (
    <tr>
      {[220, 100, 80, 60].map((w, i) => (
        <td key={i} className="px-6 py-4">
          <div className="skeleton h-3.5 rounded-md" style={{ width: w }} />
        </td>
      ))}
    </tr>
  )
}

export function MeetingsPage() {
  const navigate    = useNavigate()
  const { atMeetingLimit } = useSubscription()
  const { open: openUpgrade } = useUpgradeModal()

  const handleNewMeeting = () => {
    if (atMeetingLimit) { openUpgrade('meetings'); return }
    navigate('/meetings/new')
  }
  const [page, setPage]           = useState(1)
  const [search, setSearch]       = useState('')
  const [statusFilter, setStatus] = useState('all')
  const [showFilter, setShowFilter] = useState(false)
  const PAGE_SIZE = 20

  const { data, isLoading, isFetching } = useQuery({
    queryKey: ['meetings', 'list', page],
    queryFn:  () => meetingsApi.list(page, PAGE_SIZE),
    select:   (res) => res.data,
  })

  const allMeetings: MeetingRow[] = data?.items ?? []
  const total       = data?.total ?? 0
  const totalPages  = Math.ceil(total / PAGE_SIZE)

  // Client-side filter (server already paginates)
  const meetings = useMemo(() => {
    return allMeetings.filter((m) => {
      const matchSearch = !search || m.title.toLowerCase().includes(search.toLowerCase())
      const matchStatus = statusFilter === 'all' || m.status === statusFilter
      return matchSearch && matchStatus
    })
  }, [allMeetings, search, statusFilter])

  const activeFilters = (statusFilter !== 'all' ? 1 : 0) + (search ? 1 : 0)

  return (
    <div className="min-h-full p-8 max-w-6xl mx-auto">
      {/* ── Header ──────────────────────────────────────────────────────────── */}
      <div className="mb-6 flex items-center justify-between">
        <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}>
          <h1 className="text-2xl font-bold text-gray-900">Meetings</h1>
          <p className="mt-0.5 text-sm text-gray-400">
            {total} meeting{total !== 1 ? 's' : ''}
          </p>
        </motion.div>
        <motion.button
          initial={{ opacity: 0, x: 8 }}
          animate={{ opacity: 1, x: 0 }}
          onClick={handleNewMeeting}
          className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-700 active:scale-95 transition-all duration-150"
        >
          <Plus size={16} />
          New Meeting
        </motion.button>
      </div>

      {/* ── Filter / Search Bar ──────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {/* Search */}
        <div className="relative flex-1 min-w-48">
          <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1) }}
            placeholder="Search meetings…"
            className="w-full rounded-xl border border-gray-200 bg-white py-2.5 pl-9 pr-4 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 hover:border-gray-300 transition-colors placeholder:text-gray-300"
          />
        </div>

        {/* Status filter */}
        <div className="relative">
          <button
            onClick={() => setShowFilter((v) => !v)}
            className={clsx(
              'flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium transition-all',
              showFilter || statusFilter !== 'all'
                ? 'border-brand-300 bg-brand-50 text-brand-700'
                : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
            )}
          >
            <Filter size={14} />
            {statusFilter === 'all' ? 'Filter' : STATUS_META[statusFilter as MeetingStatus]?.label ?? 'Filter'}
            {activeFilters > 0 && (
              <span className="flex h-4 w-4 items-center justify-center rounded-full bg-brand-600 text-[10px] font-bold text-white">
                {activeFilters}
              </span>
            )}
            <ChevronDown size={13} className={clsx('transition-transform', showFilter && 'rotate-180')} />
          </button>

          <AnimatePresence>
            {showFilter && (
              <motion.div
                initial={{ opacity: 0, y: -4, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -4, scale: 0.97 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 top-full z-20 mt-1.5 w-48 overflow-hidden rounded-xl border border-gray-100 bg-white shadow-card-md"
              >
                {STATUS_FILTERS.map(({ value, label }) => (
                  <button
                    key={value}
                    onClick={() => { setStatus(value); setShowFilter(false); setPage(1) }}
                    className={clsx(
                      'flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition-colors',
                      statusFilter === value
                        ? 'bg-brand-50 text-brand-700 font-medium'
                        : 'text-gray-700 hover:bg-gray-50'
                    )}
                  >
                    {value !== 'all' && (
                      <span className={clsx('h-1.5 w-1.5 rounded-full', STATUS_META[value as MeetingStatus]?.dot ?? 'bg-gray-400')} />
                    )}
                    {label}
                  </button>
                ))}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Clear filters */}
        {(search || statusFilter !== 'all') && (
          <button
            onClick={() => { setSearch(''); setStatus('all'); setPage(1) }}
            className="text-xs font-medium text-gray-400 hover:text-gray-600 transition-colors"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* ── Table card ──────────────────────────────────────────────────────── */}
      <div className="rounded-2xl border border-gray-100 bg-white shadow-card overflow-hidden">
        {isLoading ? (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-50 bg-gray-50/60">
                <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Meeting</th>
                <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Status</th>
                <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Created</th>
                <th className="px-6 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {Array.from({ length: 5 }).map((_, i) => <SkeletonRow key={i} />)}
            </tbody>
          </table>
        ) : meetings.length === 0 ? (
          <EmptyState
            hasFilters={!!search || statusFilter !== 'all'}
            onClear={() => { setSearch(''); setStatus('all') }}
            onNew={handleNewMeeting}
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-50 bg-gray-50/60">
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Meeting</th>
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400">Status</th>
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400 hidden sm:table-cell">Created</th>
                    <th className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-widest text-gray-400 hidden md:table-cell">Date</th>
                    <th className="px-6 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-50">
                  <AnimatePresence>
                    {meetings.map((m, idx) => {
                      const meta = STATUS_META[m.status] ?? STATUS_META.pending
                      return (
                        <motion.tr
                          key={m.meeting_id}
                          initial={{ opacity: 0 }}
                          animate={{ opacity: 1 }}
                          exit={{ opacity: 0 }}
                          transition={{ duration: 0.15, delay: idx * 0.03 }}
                          className="group cursor-pointer transition-colors hover:bg-gray-50/60"
                          onClick={() => navigate(`/meetings/${m.meeting_id}`)}
                        >
                          <td className="px-6 py-4">
                            <div className="flex items-center gap-3">
                              <MeetingAvatar title={m.title} idx={idx} />
                              <span className="font-semibold text-gray-900 group-hover:text-brand-700 transition-colors">
                                {m.title}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-4">
                            <span className={clsx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium', meta.badge)}>
                              <span className={clsx('h-1.5 w-1.5 rounded-full', meta.dot)} />
                              {meta.label}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-gray-400 text-xs hidden sm:table-cell">
                            {formatDistanceToNow(new Date(m.created_at), { addSuffix: true })}
                          </td>
                          <td className="px-6 py-4 text-gray-400 text-xs hidden md:table-cell">
                            {format(new Date(m.created_at), 'MMM d, yyyy')}
                          </td>
                          <td className="px-6 py-4 text-right">
                            <ChevronRight size={15} className="ml-auto text-slate-300 group-hover:text-brand-500 transition-colors" />
                          </td>
                        </motion.tr>
                      )
                    })}
                  </AnimatePresence>
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between border-t border-gray-50 px-6 py-3.5">
                <span className="text-xs text-gray-400">
                  Page {page} of {totalPages} · {total} meetings
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    disabled={page <= 1 || isFetching}
                    onClick={() => setPage((p) => p - 1)}
                    className="flex h-8 w-8 items-center justify-center rounded-lg border border-gray-100 bg-white text-gray-500 hover:bg-gray-50 hover:border-gray-200 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                  >
                    <ChevronLeft size={14} />
                  </button>
                  {Array.from({ length: Math.min(totalPages, 5) }).map((_, i) => {
                    const p = i + 1
                    return (
                      <button
                        key={p}
                        onClick={() => setPage(p)}
                        className={clsx(
                          'flex h-8 w-8 items-center justify-center rounded-lg text-xs font-medium transition-colors',
                          page === p
                            ? 'bg-brand-600 text-white'
                            : 'border border-gray-100 bg-white text-gray-600 hover:bg-gray-50'
                        )}
                      >
                        {p}
                      </button>
                    )
                  })}
                  <button
                    disabled={page >= totalPages || isFetching}
                    onClick={() => setPage((p) => p + 1)}
                    className="flex h-8 w-8 items-center justify-center rounded-lg border border-gray-100 bg-white text-gray-500 hover:bg-gray-50 hover:border-gray-200 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                  >
                    <ChevronRight size={14} />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}

// ── Empty States ───────────────────────────────────────────────────────────────
function EmptyState({
  hasFilters, onClear, onNew,
}: {
  hasFilters: boolean; onClear: () => void; onNew: () => void;
}) {
  return (
    <div className="flex flex-col items-center py-20 text-center">
      <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-gray-100">
        <CalendarIcon size={28} className="text-gray-300" />
      </div>
      {hasFilters ? (
        <>
          <p className="text-sm font-semibold text-gray-700">No results found</p>
          <p className="mt-1 text-xs text-gray-400">Try adjusting your filters or search query</p>
          <button
            onClick={onClear}
            className="mt-4 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50 transition-colors"
          >
            Clear filters
          </button>
        </>
      ) : (
        <>
          <p className="text-sm font-semibold text-gray-700">No meetings yet</p>
          <p className="mt-1 text-xs text-gray-400">Upload a recording to extract tasks automatically</p>
          <button
            onClick={onNew}
            className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 active:scale-95 transition-all"
          >
            <Plus size={14} />
            Create your first meeting
          </button>
        </>
      )}
    </div>
  )
}
