import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { format } from 'date-fns'
import type { LucideIcon } from 'lucide-react'
import {
  Plus, TrendingUp, CheckCircle2, BarChart3,
  Upload, ListTodo, Mail, ArrowRight,
  AlertTriangle, Target, Repeat, ShieldAlert,
} from 'lucide-react'
import { meetingsApi } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import { clsx } from 'clsx'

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

// ── Stat card ──────────────────────────────────────────────────────────────────
function StatCard({
  label, value, icon: Icon, iconBg, iconColor, valueColor, trend, suffix = '',
}: {
  label: string; value: number; icon: LucideIcon;
  iconBg: string; iconColor: string; valueColor: string; trend?: string; suffix?: string;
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
            <AnimatedNumber value={value} />{suffix}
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

// ── Progress track ─────────────────────────────────────────────────────────────
function ProgressTrack({
  label, completed, total, barColor, icon: Icon, iconBg, iconColor,
}: {
  label: string; completed: number; total: number;
  barColor: string; icon: LucideIcon; iconBg: string; iconColor: string;
}) {
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0
  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className={clsx('flex h-7 w-7 items-center justify-center rounded-lg', iconBg)}>
            <Icon size={13} className={iconColor} />
          </div>
          <span className="text-sm font-semibold text-tx-primary">{label}</span>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-xs text-tx-muted tabular-nums">{completed} of {total}</span>
          <span className={clsx('w-10 text-right text-sm font-bold tabular-nums',
            pct >= 70 ? 'text-emerald-500' : pct >= 40 ? 'text-amber-500' : 'text-red-400'
          )}>
            {pct}%
          </span>
        </div>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-app-hover">
        <motion.div
          className={clsx('h-full rounded-full', barColor)}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.9, ease: 'easeOut', delay: 0.2 }}
        />
      </div>
    </div>
  )
}

// ── Mini metric card ───────────────────────────────────────────────────────────
function MiniMetric({
  label, value, icon: Icon, borderCls, bgCls, textCls, suffix = '',
}: {
  label: string; value: number; icon: LucideIcon;
  borderCls: string; bgCls: string; textCls: string; suffix?: string;
}) {
  return (
    <div className={clsx('flex items-center gap-3 rounded-xl border p-4', borderCls, bgCls)}>
      <Icon size={18} className={textCls} />
      <div>
        <p className={clsx('text-xl font-bold tabular-nums', textCls)}>
          <AnimatedNumber value={Math.round(value)} />{suffix}
        </p>
        <p className="text-xs text-tx-muted">{label}</p>
      </div>
    </div>
  )
}

// ── Quick action card ──────────────────────────────────────────────────────────
function QuickAction({
  icon: Icon, title, desc, onClick, accent,
}: {
  icon: LucideIcon; title: string; desc: string; onClick?: () => void; accent: string;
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

// ── Dashboard page ─────────────────────────────────────────────────────────────
export function DashboardPage() {
  const user      = useAuthStore((s) => s.user)
  const navigate  = useNavigate()
  const firstName = user?.name?.split(' ')[0] ?? 'there'
  const today     = format(new Date(), 'EEEE, MMMM d')

  const { data, isLoading: meetingsLoading } = useQuery({
    queryKey: ['meetings', 'list'],
    queryFn:  () => meetingsApi.list(1, 50),
    select:   (res) => res.data,
  })

  const { data: statsData, isLoading: statsLoading } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn:  () => meetingsApi.stats(),
    select:   (res) => res.data,
  })

  const isLoading = meetingsLoading || statsLoading

  const total     = data?.total ?? 0
  const meetings  = data?.items ?? []
  const completed = meetings.filter((m: { status: string }) => m.status === 'completed').length

  const ts = {
    totalTasks:        statsData?.total_tasks        ?? 0,
    tasksCompleted:    statsData?.tasks_completed     ?? 0,
    followupTasks:     statsData?.followup_tasks      ?? 0,
    followupCompleted: statsData?.followup_completed  ?? 0,
    overdueCount:      statsData?.overdue_tasks       ?? 0,
    blockedCount:      statsData?.blocked_tasks       ?? 0,
    avgRatio:          statsData?.avg_completion_ratio ?? 0,
  }
  const regularTasks     = ts.totalTasks     - ts.followupTasks
  const regularCompleted = ts.tasksCompleted - ts.followupCompleted

  return (
    <div className="min-h-full p-8 max-w-6xl mx-auto">

      {/* ── Header ──────────────────────────────────────────────────────────── */}
      <div className="mb-8 flex items-start justify-between">
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
          <p className="text-xs font-medium text-tx-muted uppercase tracking-widest">{today}</p>
          <h1 className="mt-1 text-2xl font-bold text-tx-primary">Good day, {firstName}</h1>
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
            <StatCard
              label="Total Meetings"
              value={total}
              icon={BarChart3}
              iconBg="bg-brand-50"
              iconColor="text-brand-600"
              valueColor="text-tx-primary"
              trend={`${completed} completed`}
            />
            <StatCard
              label="Tasks Extracted"
              value={ts.totalTasks}
              icon={ListTodo}
              iconBg="bg-purple-50"
              iconColor="text-purple-600"
              valueColor="text-purple-700"
              trend={`${ts.followupTasks} follow-ups`}
            />
            <StatCard
              label="Tasks Completed"
              value={ts.tasksCompleted}
              icon={CheckCircle2}
              iconBg="bg-emerald-50"
              iconColor="text-emerald-600"
              valueColor="text-emerald-700"
              trend={ts.overdueCount > 0 ? `${ts.overdueCount} overdue` : 'On track'}
            />
            <StatCard
              label="Avg Completion"
              value={Math.round(ts.avgRatio)}
              icon={Target}
              iconBg="bg-brand-50"
              iconColor="text-brand-600"
              valueColor="text-brand-700"
              suffix="%"
              trend="per meeting"
            />
          </>
        )}
      </div>

      {/* ── Main content 2-col ──────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">

        {/* Task execution panel — 2/3 width */}
        <div className="lg:col-span-2">
          <div className="rounded-2xl border border-app-border bg-app-surface shadow-card">
            <div className="flex items-center justify-between border-b border-app-border px-6 py-4">
              <div>
                <h2 className="text-sm font-bold text-tx-primary">Task Execution Overview</h2>
                <p className="mt-0.5 text-xs text-tx-muted">Completion status across all meetings</p>
              </div>
              <button
                onClick={() => navigate('/meetings')}
                className="flex items-center gap-1 text-xs font-semibold text-brand-600 hover:text-brand-700"
              >
                View meetings
                <ArrowRight size={12} />
              </button>
            </div>

            {statsLoading ? (
              <div className="px-6 py-5 space-y-5">
                <Skeleton className="h-8 w-full" />
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
                <div className="grid grid-cols-3 gap-3">
                  <Skeleton className="h-16" />
                  <Skeleton className="h-16" />
                  <Skeleton className="h-16" />
                </div>
              </div>
            ) : (
              <div className="px-6 py-5 space-y-6">

                {/* Overdue alert */}
                {ts.overdueCount > 0 && (
                  <motion.div
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3"
                  >
                    <AlertTriangle size={15} className="shrink-0 text-amber-600" />
                    <p className="text-sm font-medium text-amber-800">
                      {ts.overdueCount} overdue task{ts.overdueCount !== 1 ? 's' : ''} need
                      {ts.overdueCount === 1 ? 's' : ''} attention
                    </p>
                    <button
                      onClick={() => navigate('/meetings')}
                      className="ml-auto text-xs font-semibold text-amber-700 underline underline-offset-2 hover:text-amber-900"
                    >
                      Review
                    </button>
                  </motion.div>
                )}

                {/* Progress bars */}
                <div className="space-y-5">
                  <ProgressTrack
                    label="Regular Tasks"
                    completed={regularCompleted}
                    total={regularTasks}
                    barColor="bg-emerald-500"
                    icon={CheckCircle2}
                    iconBg="bg-emerald-50"
                    iconColor="text-emerald-600"
                  />
                  <ProgressTrack
                    label="Follow-up Tasks"
                    completed={ts.followupCompleted}
                    total={ts.followupTasks}
                    barColor="bg-violet-500"
                    icon={Repeat}
                    iconBg="bg-violet-50"
                    iconColor="text-violet-600"
                  />
                </div>

                {/* Mini metrics row */}
                <div className="grid grid-cols-3 gap-3">
                  <MiniMetric
                    label="Avg completion"
                    value={ts.avgRatio}
                    suffix="%"
                    icon={Target}
                    borderCls="border-brand-100"
                    bgCls="bg-brand-50"
                    textCls="text-brand-700"
                  />
                  <MiniMetric
                    label="Overdue tasks"
                    value={ts.overdueCount}
                    icon={AlertTriangle}
                    borderCls={ts.overdueCount > 0 ? 'border-amber-200' : 'border-app-border'}
                    bgCls={ts.overdueCount > 0 ? 'bg-amber-50' : 'bg-app-surface'}
                    textCls={ts.overdueCount > 0 ? 'text-amber-700' : 'text-tx-muted'}
                  />
                  <MiniMetric
                    label="Blocked tasks"
                    value={ts.blockedCount}
                    icon={ShieldAlert}
                    borderCls={ts.blockedCount > 0 ? 'border-red-200' : 'border-app-border'}
                    bgCls={ts.blockedCount > 0 ? 'bg-red-50' : 'bg-app-surface'}
                    textCls={ts.blockedCount > 0 ? 'text-red-700' : 'text-tx-muted'}
                  />
                </div>

              </div>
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
            title="Review Meetings"
            desc="View all meetings and approve pending tasks"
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
