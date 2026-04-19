import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { format, formatDistanceToNow } from 'date-fns'
import type { LucideIcon } from 'lucide-react'
import {
  Plus, TrendingUp, Clock, CheckCircle2, BarChart3,
  Upload, ListTodo, Mail, ArrowRight, ChevronRight,
  CalendarDays,
} from 'lucide-react'
import { meetingsApi } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import { clsx } from 'clsx'
import type { MeetingStatus } from '@/types'

// ── Status badge config ────────────────────────────────────────────────────────
const STATUS_BADGE: Record<MeetingStatus, { label: string; bg: string; border: string; dot: string; text: string }> = {
  pending:               { label: 'Pending',       bg: 'bg-amber-50',    border: 'border-amber-200',   dot: 'bg-amber-400',    text: 'text-amber-700'    },
  processing:            { label: 'Processing',    bg: 'bg-sky-50',      border: 'border-sky-200',     dot: 'bg-sky-400',      text: 'text-sky-700'      },
  needs_speaker_mapping: { label: 'Map Speakers',  bg: 'bg-amber-50',    border: 'border-amber-200',   dot: 'bg-amber-400',    text: 'text-amber-700'    },
  needs_review:          { label: 'Needs Review',  bg: 'bg-violet-50',   border: 'border-violet-200',  dot: 'bg-violet-500',   text: 'text-violet-700'   },
  needs_confirmation:    { label: 'Review Tasks',  bg: 'bg-violet-50',   border: 'border-violet-200',  dot: 'bg-violet-500',   text: 'text-violet-700'   },
  active:                { label: 'Active',        bg: 'bg-emerald-50',  border: 'border-emerald-200', dot: 'bg-emerald-500',  text: 'text-emerald-700'  },
  completed:             { label: 'Completed',     bg: 'bg-blue-50',     border: 'border-blue-200',    dot: 'bg-blue-500',     text: 'text-blue-700'     },
  processing_failed:     { label: 'Failed',        bg: 'bg-red-50',      border: 'border-red-200',     dot: 'bg-red-500',      text: 'text-red-700'      },
  cancelled:             { label: 'Cancelled',     bg: 'bg-slate-100',   border: 'border-slate-200',   dot: 'bg-slate-400',    text: 'text-slate-500'    },
}

interface MeetingRow {
  meeting_id: string
  title:      string
  status:     MeetingStatus
  created_at: string
}

// ── Animated number ────────────────────────────────────────────────────────────
function AnimatedNumber({ value }: { value: number }) {
  const [display, setDisplay] = useState(0)
  const prevRef = useRef(value)
  useEffect(() => {
    const start = prevRef.current
    const diff  = value - start
    if (diff === 0) return
    let frame = 0
    const total = 30
    const timer = setInterval(() => {
      frame++
      setDisplay(Math.round(start + diff * (frame / total)))
      if (frame >= total) { clearInterval(timer); prevRef.current = value }
    }, 16)
    return () => clearInterval(timer)
  }, [value])
  return <>{display}</>
}

// ── Skeleton ───────────────────────────────────────────────────────────────────
function Skeleton({ className = '' }: { className?: string }) {
  return <div className={clsx('skeleton rounded-lg', className)} />
}

// ── Stat Card ──────────────────────────────────────────────────────────────────
function StatCard({
  label, value, icon: Icon, iconBg, iconColor, valueColor, trend,
}: {
  label: string; value: number; icon: LucideIcon;
  iconBg: string; iconColor: string; valueColor: string; trend?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="rounded-2xl border border-app-border bg-app-surface p-5 shadow-card card-hover"
    >
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-tx-muted">{label}</p>
          <p className={clsx('mt-2 text-3xl font-bold tracking-tight', valueColor)}>
            <AnimatedNumber value={value} />
          </p>
          {trend && (
            <p className="mt-1 flex items-center gap-1 text-xs text-tx-muted">
              <TrendingUp size={11} className="text-emerald-400" />
              {trend}
            </p>
          )}
        </div>
        <div className={clsx('flex h-10 w-10 items-center justify-center rounded-xl', iconBg)}>
          <Icon size={18} className={iconColor} />
        </div>
      </div>
    </motion.div>
  )
}

// ── Meeting avatar ─────────────────────────────────────────────────────────────
const AVATAR_PALETTES = [
  'bg-brand-100 text-brand-700',
  'bg-purple-100 text-purple-700',
  'bg-emerald-100 text-emerald-700',
  'bg-amber-100 text-amber-700',
  'bg-rose-100 text-rose-700',
]

function MeetingAvatar({ title, idx }: { title: string; idx: number }) {
  const letters = title.split(' ').slice(0, 2).map((w) => w[0]).join('').toUpperCase()
  return (
    <div className={clsx('flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-xs font-bold', AVATAR_PALETTES[idx % AVATAR_PALETTES.length])}>
      {letters}
    </div>
  )
}

// ── Quick action card ──────────────────────────────────────────────────────────
function QuickAction({
  icon: Icon, title, desc, onClick, accent,
}: {
  icon: LucideIcon;
  title: string; desc: string; onClick?: () => void; accent: string;
}) {
  return (
    <motion.button
      whileHover={{ y: -1 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className="group flex items-start gap-4 rounded-2xl border border-app-border bg-app-surface p-5 text-left transition-all duration-200 w-full hover:border-brand-300 hover:bg-app-hover"
    >
      <div className={clsx('flex h-10 w-10 shrink-0 items-center justify-center rounded-xl', accent)}>
        <Icon size={18} className="text-white" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between">
          <p className="text-sm font-semibold text-tx-primary">{title}</p>
          <ArrowRight size={14} className="text-tx-disabled group-hover:text-brand-400 group-hover:translate-x-0.5 transition-all" />
        </div>
        <p className="mt-0.5 text-xs text-tx-muted leading-relaxed">{desc}</p>
      </div>
    </motion.button>
  )
}

// ── Status badge ───────────────────────────────────────────────────────────────
function StatusBadge({ status }: { status: MeetingStatus }) {
  const cfg = STATUS_BADGE[status] ?? STATUS_BADGE.pending
  return (
    <span className={clsx('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium', cfg.bg, cfg.border, cfg.text)}>
      <span className={clsx('h-1.5 w-1.5 rounded-full', cfg.dot, status === 'processing' && 'animate-pulse')} />
      {cfg.label}
    </span>
  )
}

// ── Empty state ────────────────────────────────────────────────────────────────
function EmptyMeetings({ onNew }: { onNew: () => void }) {
  return (
    <div className="flex flex-col items-center py-14 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-app-hover">
        <CalendarDays size={26} className="text-tx-muted" />
      </div>
      <p className="text-sm font-semibold text-tx-primary">No meetings yet</p>
      <p className="mt-1 text-xs text-tx-muted">Upload a recording to get started</p>
      <button
        onClick={onNew}
        className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-app-border bg-app-surface px-4 py-2 text-sm font-medium text-tx-body hover:border-brand-400 hover:text-tx-primary transition-colors"
      >
        <Plus size={14} />
        Create your first meeting
      </button>
    </div>
  )
}

// ── Dashboard page ─────────────────────────────────────────────────────────────
export function DashboardPage() {
  const user      = useAuthStore((s) => s.user)
  const navigate  = useNavigate()
  const firstName = user?.name?.split(' ')[0] ?? 'there'
  const today     = format(new Date(), 'EEEE, MMMM d')

  const { data, isLoading } = useQuery({
    queryKey: ['meetings', 'list'],
    queryFn:  () => meetingsApi.list(1, 50),
    select:   (res) => res.data,
  })

  const meetings: MeetingRow[] = data?.items ?? []
  const total    = data?.total ?? 0

  const stats = {
    total,
    review:    meetings.filter((m) => ['needs_review', 'needs_speaker_mapping', 'needs_confirmation'].includes(m.status)).length,
    active:    meetings.filter((m) => m.status === 'active').length,
    completed: meetings.filter((m) => m.status === 'completed').length,
  }

  const recent = meetings.slice(0, 5)

  return (
    <div className="min-h-full p-8 max-w-6xl mx-auto">
      {/* ── Header ──────────────────────────────────────────────────────────── */}
      <div className="mb-8 flex items-start justify-between">
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
          <p className="text-xs font-medium text-tx-muted uppercase tracking-widest">{today}</p>
          <h1 className="mt-1 text-2xl font-bold text-tx-primary">
            Good day, {firstName}
          </h1>
        </motion.div>
        <motion.button
          initial={{ opacity: 0, x: 8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.3, delay: 0.1 }}
          onClick={() => navigate('/meetings/new')}
          className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-glow-sm hover:bg-brand-500 hover:shadow-glow-md active:scale-95 transition-all duration-150"
        >
          <Plus size={16} />
          New Meeting
        </motion.button>
      </div>

      {/* ── Stats row ───────────────────────────────────────────────────────── */}
      <div className="mb-8 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {isLoading ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28" />)
        ) : (
          <>
            <StatCard label="Total Meetings" value={stats.total}     icon={BarChart3}    iconBg="bg-brand-50"    iconColor="text-brand-600"   valueColor="text-tx-primary"    trend="+2 this week" />
            <StatCard label="In Review"      value={stats.review}    icon={Clock}        iconBg="bg-purple-50"   iconColor="text-purple-600"  valueColor="text-purple-700"    trend="Needs attention" />
            <StatCard label="Active"         value={stats.active}    icon={TrendingUp}   iconBg="bg-emerald-50"  iconColor="text-emerald-600" valueColor="text-emerald-700"   trend="On track" />
            <StatCard label="Completed"      value={stats.completed} icon={CheckCircle2} iconBg="bg-brand-50"    iconColor="text-brand-600"   valueColor="text-brand-700" />
          </>
        )}
      </div>

      {/* ── Main content 2-col ──────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Recent meetings — 2/3 width */}
        <div className="lg:col-span-2">
          <div className="rounded-2xl border border-app-border bg-app-surface shadow-card">
            <div className="flex items-center justify-between border-b border-app-border px-6 py-4">
              <h2 className="text-sm font-bold text-tx-primary">Recent Meetings</h2>
              <button
                onClick={() => navigate('/meetings')}
                className="flex items-center gap-1 text-xs font-semibold text-brand-600 hover:text-brand-700"
              >
                View all
                <ChevronRight size={12} />
              </button>
            </div>

            {isLoading ? (
              <div className="divide-y divide-app-border px-6 py-2">
                {Array.from({ length: 4 }).map((_, i) => (
                  <div key={i} className="flex items-center gap-4 py-3.5">
                    <Skeleton className="h-9 w-9 shrink-0 !rounded-xl" />
                    <div className="flex-1 space-y-1.5">
                      <Skeleton className="h-3 w-36" />
                      <Skeleton className="h-2.5 w-20" />
                    </div>
                    <Skeleton className="h-5 w-20 !rounded-full" />
                  </div>
                ))}
              </div>
            ) : recent.length === 0 ? (
              <EmptyMeetings onNew={() => navigate('/meetings/new')} />
            ) : (
              <ul className="divide-y divide-app-border">
                {recent.map((m, idx) => (
                  <li key={m.meeting_id}>
                    <button
                      onClick={() => navigate(`/meetings/${m.meeting_id}`)}
                      className="group flex w-full items-center gap-4 px-6 py-3.5 text-left transition-colors hover:bg-app-hover"
                    >
                      <MeetingAvatar title={m.title} idx={idx} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-tx-primary group-hover:text-brand-600 transition-colors">
                          {m.title}
                        </p>
                        <p className="mt-0.5 text-xs text-tx-muted">
                          {formatDistanceToNow(new Date(m.created_at), { addSuffix: true })}
                        </p>
                      </div>
                      <StatusBadge status={m.status} />
                      <ChevronRight size={14} className="shrink-0 text-tx-disabled group-hover:text-brand-400 transition-colors" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Quick actions — 1/3 width */}
        <div className="space-y-4">
          <h2 className="text-sm font-bold text-tx-primary px-1">Quick Actions</h2>
          <QuickAction
            icon={Upload}
            title="Upload Recording"
            desc="Transcribe audio or video and extract tasks"
            accent="bg-brand-600"
            onClick={() => navigate('/meetings/new')}
          />
          <QuickAction
            icon={ListTodo}
            title="View Pending Tasks"
            desc="Review meetings awaiting your approval"
            accent="bg-purple-600"
            onClick={() => navigate('/meetings')}
          />
          <QuickAction
            icon={Mail}
            title="Send Follow-ups"
            desc="Dispatch email notifications to assignees"
            accent="bg-emerald-600"
            onClick={() => navigate('/meetings')}
          />
        </div>
      </div>
    </div>
  )
}
