import { useId, useMemo, useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { format } from 'date-fns'
import {
  AreaChart, Area,
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell,
} from 'recharts'
import {
  Plus, BarChart3, ListTodo, CheckCircle2, Target,
  Upload, Mail, ArrowRight, ShieldAlert, Clock,
  FileText, Repeat,
} from 'lucide-react'
import { meetingsApi } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import { useSubscription } from '@/hooks/useSubscription'
import { useUpgradeModal } from '@/context/SubscriptionContext'

// ── Palette ─────────────────────────────────────────────────────────────────
const C = {
  50:  '#ecfeff', 100: '#cffafe', 200: '#a5f3fc', 300: '#67e8f9',
  400: '#22d3ee', 500: '#06b6d4', 600: '#0891b2', 700: '#0e7490',
}
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

const STATUS_BADGE: Record<string, { bg: string; color: string; label: string }> = {
  completed:             { bg: '#f0fdf4', color: '#16a34a', label: 'Completed'  },
  active:                { bg: '#eff6ff', color: '#0284c7', label: 'In Progress' },
  needs_review:          { bg: '#faf5ff', color: '#7c3aed', label: 'Review'     },
  needs_confirmation:    { bg: '#faf5ff', color: '#7c3aed', label: 'Review'     },
  needs_speaker_mapping: { bg: '#fff7ed', color: '#c2410c', label: 'Processing' },
  processing:            { bg: '#eff6ff', color: '#0284c7', label: 'Processing' },
  pending:               { bg: '#f8fafc', color: '#64748b', label: 'Pending'    },
  processing_failed:     { bg: '#fef2f2', color: '#dc2626', label: 'Failed'     },
  cancelled:             { bg: '#f8fafc', color: '#94a3b8', label: 'Cancelled'  },
}

// ── Types ────────────────────────────────────────────────────────────────────
interface RecentMeeting {
  meeting_id: string
  title: string
  status: string
  date: string
  task_count: number
  done_count: number
}

interface StatsData {
  total_tasks: number
  tasks_completed: number
  followup_tasks: number
  followup_completed: number
  overdue_tasks: number
  blocked_tasks: number
  avg_completion_ratio: number
  total_meetings: number
  weekly_meetings: number[]
  recent_meetings: RecentMeeting[]
}

// ── Skeleton ─────────────────────────────────────────────────────────────────
function Skel({ h, w = '100%' }: { h: number; w?: string | number }) {
  return (
    <div className="skeleton rounded-xl" style={{ height: h, width: w }} />
  )
}

// ── Animated number ──────────────────────────────────────────────────────────
function AnimNum({ val, suffix = '' }: { val: number; suffix?: string }) {
  const [n, setN] = useState(0)
  useEffect(() => {
    let frame = 0
    const total = 36
    const id = setInterval(() => {
      frame++
      setN(Math.round(val * (frame / total)))
      if (frame >= total) { clearInterval(id); setN(val) }
    }, 14)
    return () => clearInterval(id)
  }, [val])
  return <>{n}{suffix}</>
}

// ── Sparkline ────────────────────────────────────────────────────────────────
function Spark({ data, color }: { data: number[]; color: string }) {
  const id = useId().replace(/:/g, '')
  const chartData = data.map((v, i) => ({ i, v }))
  return (
    <AreaChart width={64} height={28} data={chartData} margin={{ top: 2, right: 0, bottom: 0, left: 0 }}>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stopColor={color} stopOpacity={0.3} />
          <stop offset="100%" stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      <Area type="monotone" dataKey="v" stroke={color} strokeWidth={1.5}
        fill={`url(#${id})`} dot={false} isAnimationActive={false} />
    </AreaChart>
  )
}

// ── Stat card ────────────────────────────────────────────────────────────────
function StatCard({
  label, value, suffix = '', icon: Icon, iconColor, iconBg,
  trend, trendPositive = true, sparkData, sparkColor, delay = 0,
}: {
  label: string; value: number; suffix?: string
  icon: React.ElementType; iconColor: string; iconBg: string
  trend?: string; trendPositive?: boolean
  sparkData: number[]; sparkColor: string; delay?: number
}) {
  const [vis, setVis] = useState(false)
  useEffect(() => { const t = setTimeout(() => setVis(true), delay + 60); return () => clearTimeout(t) }, [delay])

  return (
    <div style={{
      background: '#fff', borderRadius: 16, padding: '20px 22px',
      boxShadow: '0 1px 3px rgba(0,0,0,0.04)', border: '1px solid #e0f2fe',
      display: 'flex', flexDirection: 'column', gap: 12,
      opacity: vis ? 1 : 0, transform: vis ? 'none' : 'translateY(14px)',
      transition: 'opacity .35s ease, transform .35s ease',
    }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div>
          <p style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '.07em', color: '#94a3b8' }}>
            {label}
          </p>
          <p style={{ fontSize: 30, fontWeight: 800, color: '#0c1a2e', lineHeight: 1.15, marginTop: 6, letterSpacing: '-.02em' }}>
            <AnimNum val={value} suffix={suffix} />
          </p>
          {trend && (
            <p style={{ marginTop: 5, fontSize: 11, fontWeight: 500, display: 'flex', alignItems: 'center', gap: 4,
              color: trendPositive ? '#10b981' : '#f59e0b' }}>
              ↑ {trend}
            </p>
          )}
        </div>
        <div style={{
          width: 40, height: 40, borderRadius: 12, background: iconBg, flexShrink: 0,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <Icon size={17} color={iconColor} />
        </div>
      </div>
      <Spark data={sparkData} color={sparkColor} />
    </div>
  )
}

// ── Donut chart ───────────────────────────────────────────────────────────────
function DonutChart({ completed, total }: { completed: number; total: number }) {
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0
  return (
    <div style={{ position: 'relative', width: 72, height: 72, flexShrink: 0 }}>
      <PieChart width={72} height={72}>
        <Pie
          data={[{ value: pct }, { value: Math.max(0, 100 - pct) }]}
          cx={36} cy={36} innerRadius={25} outerRadius={34}
          startAngle={90} endAngle={-270} dataKey="value" stroke="none"
          animationBegin={0} animationDuration={900}
        >
          <Cell fill={C[500]} />
          <Cell fill={C[100]} />
        </Pie>
      </PieChart>
      <div style={{
        position: 'absolute', inset: 0,
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      }}>
        <span style={{ fontSize: 14, fontWeight: 800, color: '#0c1a2e', lineHeight: 1 }}>{pct}</span>
        <span style={{ fontSize: 8, color: '#64748b', fontWeight: 600, marginTop: 1 }}>%</span>
      </div>
    </div>
  )
}

// ── Bar chart tooltip ────────────────────────────────────────────────────────
function BarTip({ active, payload, label }: { active?: boolean; payload?: Array<{ value: number }>; label?: string }) {
  if (!active || !payload?.length) return null
  return (
    <div style={{ background: '#fff', border: '1px solid #e0f2fe', borderRadius: 8, padding: '6px 12px', fontSize: 12 }}>
      <p style={{ fontWeight: 700, color: '#0c1a2e' }}>{payload[0].value} meeting{payload[0].value !== 1 ? 's' : ''}</p>
      <p style={{ color: '#94a3b8', marginTop: 2 }}>{label}</p>
    </div>
  )
}

// ── Progress row ─────────────────────────────────────────────────────────────
function ProgressRow({
  label, done, total, color, icon: Icon, iconColor, iconBg,
}: {
  label: string; done: number; total: number; color: string
  icon: React.ElementType; iconColor: string; iconBg: string
}) {
  const pct = total > 0 ? Math.round((done / total) * 100) : 0
  const [width, setWidth] = useState(0)
  useEffect(() => { const t = setTimeout(() => setWidth(pct), 200); return () => clearTimeout(t) }, [pct])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ width: 24, height: 24, borderRadius: 7, background: iconBg, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
            <Icon size={12} color={iconColor} />
          </div>
          <span style={{ fontSize: 13, fontWeight: 600, color: '#0c1a2e' }}>{label}</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <span style={{ fontSize: 11, color: '#94a3b8', fontWeight: 500 }}>{done} / {total}</span>
          <span style={{
            fontSize: 12, fontWeight: 700, minWidth: 34, textAlign: 'right',
            color: pct >= 70 ? '#10b981' : pct >= 40 ? '#f59e0b' : '#ef4444',
          }}>{pct}%</span>
        </div>
      </div>
      <div style={{ height: 7, background: '#f0f9ff', borderRadius: 99, overflow: 'hidden', border: '1px solid #e0f2fe' }}>
        <div style={{ height: '100%', width: `${width}%`, background: color, borderRadius: 99, transition: 'width 0.9s cubic-bezier(.4,0,.2,1)' }} />
      </div>
    </div>
  )
}

// ── Quick action ──────────────────────────────────────────────────────────────
function QuickAction({
  icon: Icon, title, desc, accentBg, onClick,
}: {
  icon: React.ElementType; title: string; desc: string; accentBg: string; onClick?: () => void
}) {
  const [hov, setHov] = useState(false)
  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHov(true)} onMouseLeave={() => setHov(false)}
      style={{
        width: '100%', textAlign: 'left', cursor: 'pointer',
        background: hov ? '#f8fafc' : '#fff',
        border: `1px solid ${hov ? '#bae6fd' : '#e0f2fe'}`, borderRadius: 13, padding: '13px 15px',
        transition: 'all .18s', display: 'flex', alignItems: 'center', gap: 13,
        transform: hov ? 'translateY(-1px)' : 'none',
        boxShadow: hov ? '0 4px 14px rgba(6,182,212,.09)' : 'none',
      }}
    >
      <div style={{ width: 36, height: 36, borderRadius: 10, background: accentBg, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
        <Icon size={15} color="#fff" />
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <p style={{ fontSize: 13, fontWeight: 700, color: '#0c1a2e', marginBottom: 2 }}>{title}</p>
        <p style={{ fontSize: 11, color: '#64748b', lineHeight: 1.4 }}>{desc}</p>
      </div>
      <ArrowRight size={13} color={hov ? C[600] : '#cbd5e1'} />
    </button>
  )
}

// ── Meeting row ───────────────────────────────────────────────────────────────
function MeetingRow({ m }: { m: RecentMeeting }) {
  const s = STATUS_BADGE[m.status] ?? STATUS_BADGE.pending
  const pct = m.task_count > 0 ? Math.round((m.done_count / m.task_count) * 100) : 0
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 0', borderBottom: '1px solid #f8fafc' }}>
      <div style={{ width: 34, height: 34, borderRadius: 9, background: C[50], display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
        <FileText size={14} color={C[600]} />
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <p style={{ fontSize: 13, fontWeight: 600, color: '#0c1a2e', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{m.title}</p>
        <p style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>{m.date} · {m.task_count} tasks</p>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
        <div style={{ width: 48, height: 4, background: '#e0f2fe', borderRadius: 99, overflow: 'hidden' }}>
          <div style={{ height: '100%', width: `${pct}%`, background: C[500], borderRadius: 99 }} />
        </div>
        <span style={{ fontSize: 10, fontWeight: 600, padding: '3px 9px', borderRadius: 99, background: s.bg, color: s.color, whiteSpace: 'nowrap' }}>
          {s.label}
        </span>
      </div>
    </div>
  )
}

// ── Health row ────────────────────────────────────────────────────────────────
function HealthRow({ label, val, color }: { label: string; val: number; color: string }) {
  const [w, setW] = useState(0)
  useEffect(() => { const t = setTimeout(() => setW(val), 300); return () => clearTimeout(t) }, [val])
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 5 }}>
        <span style={{ fontSize: 11, color: '#64748b', fontWeight: 500 }}>{label}</span>
        <span style={{ fontSize: 11, fontWeight: 700, color }}>{val}%</span>
      </div>
      <div style={{ height: 5, background: '#f0f9ff', borderRadius: 99 }}>
        <div style={{ height: '100%', width: `${w}%`, background: color, borderRadius: 99, transition: 'width 1s cubic-bezier(.4,0,.2,1)' }} />
      </div>
    </div>
  )
}

// ── Mini card ─────────────────────────────────────────────────────────────────
function MiniCard({
  icon: Icon, iconColor, iconBg, title, titleColor, value, valueColor, sub, subColor, borderColor, bg,
}: {
  icon: React.ElementType; iconColor: string; iconBg: string
  title: string; titleColor: string; value: number; valueColor: string
  sub?: string; subColor?: string; borderColor: string; bg: string
}) {
  return (
    <div style={{ background: bg, borderRadius: 14, padding: '14px 16px', border: `1px solid ${borderColor}` }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
        <div style={{ width: 28, height: 28, borderRadius: 8, background: iconBg, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Icon size={13} color={iconColor} />
        </div>
        <p style={{ fontSize: 12, fontWeight: 700, color: titleColor }}>{title}</p>
      </div>
      <p style={{ fontSize: 24, fontWeight: 800, color: valueColor }}><AnimNum val={value} /></p>
      {sub && <p style={{ fontSize: 10, color: subColor ?? '#94a3b8', marginTop: 3 }}>{sub}</p>}
    </div>
  )
}

// ── Card wrapper ──────────────────────────────────────────────────────────────
function Card({ children, style = {} }: { children: React.ReactNode; style?: React.CSSProperties }) {
  return (
    <div style={{
      background: '#fff', borderRadius: 16, border: '1px solid #e0f2fe',
      boxShadow: '0 1px 3px rgba(0,0,0,0.03)', ...style,
    }}>
      {children}
    </div>
  )
}

// ── Dashboard page ────────────────────────────────────────────────────────────
export function DashboardPage() {
  const user     = useAuthStore((s) => s.user)
  const navigate = useNavigate()
  const { atMeetingLimit } = useSubscription()
  const { open: openUpgrade } = useUpgradeModal()
  const firstName = user?.name?.split(' ')[0] ?? 'there'

  const handleNewMeeting = () => {
    if (atMeetingLimit) { openUpgrade('meetings'); return }
    navigate('/meetings/new')
  }
  const today    = format(new Date(), "EEEE, MMMM d")

  const { data: statsData, isLoading } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn:  () => meetingsApi.stats(),
    select:   (res) => res.data as StatsData,
  })

  const ts = {
    totalMeetings:     statsData?.total_meetings       ?? 0,
    totalTasks:        statsData?.total_tasks          ?? 0,
    tasksCompleted:    statsData?.tasks_completed      ?? 0,
    followupTasks:     statsData?.followup_tasks       ?? 0,
    followupCompleted: statsData?.followup_completed   ?? 0,
    overdueCount:      statsData?.overdue_tasks        ?? 0,
    blockedCount:      statsData?.blocked_tasks        ?? 0,
    avgRatio:          statsData?.avg_completion_ratio ?? 0,
  }

  const regularTasks     = ts.totalTasks     - ts.followupTasks
  const regularCompleted = ts.tasksCompleted - ts.followupCompleted

  const weeklyData = useMemo(() => {
    const w = statsData?.weekly_meetings ?? [0, 0, 0, 0, 0, 0, 0]
    return w.map((v, i) => ({ day: DAYS[i], meetings: v }))
  }, [statsData])

  const recentMeetings: RecentMeeting[] = statsData?.recent_meetings ?? []

  // Health metrics derived from stats
  const onTimeRate    = ts.totalTasks > 0 ? Math.round(((ts.totalTasks - ts.overdueCount) / ts.totalTasks) * 100) : 100
  const followupRate  = ts.followupTasks > 0 ? Math.round((ts.followupCompleted / ts.followupTasks) * 100) : 0
  const resolutionRate = ts.totalTasks > 0 ? Math.round((ts.tasksCompleted / ts.totalTasks) * 100) : 0

  // Sparkline data — synthetic trend ending at current value
  const mkSpark = (v: number) => [.3, .5, .45, .65, .7, .85, 1].map(f => Math.round(v * f))

  const barColors = ['#06b6d4', '#22d3ee', '#67e8f9', '#a5f3fc', '#cffafe', '#06b6d4', '#22d3ee']

  return (
    <div style={{ padding: '28px 32px', minHeight: '100%' }}>

      {/* ── Header ──────────────────────────────────────────────────── */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 28 }}>
        <div>
          <p style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '.08em', color: '#94a3b8' }}>
            {today}
          </p>
          <h1 style={{ fontSize: 26, fontWeight: 800, color: '#0c1a2e', marginTop: 4, letterSpacing: '-.025em' }}>
            Good day, {firstName}
          </h1>
        </div>
        <button
          onClick={handleNewMeeting}
          style={{
            display: 'flex', alignItems: 'center', gap: 8, padding: '10px 20px',
            background: `linear-gradient(135deg,${C[500]},${C[700]})`,
            color: '#fff', border: 'none', borderRadius: 12, fontSize: 13, fontWeight: 700,
            cursor: 'pointer', boxShadow: `0 4px 16px ${C[500]}40`, transition: 'all .15s',
          }}
          onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.transform = 'translateY(-1px)' }}
          onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.transform = 'none' }}
        >
          <Plus size={15} color="#fff" /> New Meeting
        </button>
      </div>

      {/* ── Stat cards ──────────────────────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 16, marginBottom: 22 }}>
        {isLoading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <div key={i} style={{ background: '#fff', borderRadius: 16, padding: '20px 22px', border: '1px solid #e0f2fe', height: 140 }}>
              <Skel h={11} w="60%" /><div style={{ marginTop: 8 }}><Skel h={30} w="40%" /></div>
              <div style={{ marginTop: 12 }}><Skel h={28} /></div>
            </div>
          ))
        ) : (
          <>
            <StatCard label="Total Meetings"  value={ts.totalMeetings}          sparkData={mkSpark(ts.totalMeetings)}  sparkColor={C[500]} icon={BarChart3}    iconColor={C[600]} iconBg={C[50]}      trend="All time"          delay={0}   />
            <StatCard label="Tasks Extracted" value={ts.totalTasks}             sparkData={mkSpark(ts.totalTasks)}     sparkColor="#8b5cf6" icon={ListTodo}     iconColor="#7c3aed" iconBg="#faf5ff"   trend={`${ts.followupTasks} follow-ups`} delay={60}  />
            <StatCard label="Tasks Completed" value={ts.tasksCompleted}         sparkData={mkSpark(ts.tasksCompleted)} sparkColor="#10b981" icon={CheckCircle2} iconColor="#16a34a" iconBg="#f0fdf4"   trend={ts.overdueCount > 0 ? `${ts.overdueCount} overdue` : 'On track'} trendPositive={ts.overdueCount === 0} delay={120} />
            <StatCard label="Avg Completion"  value={Math.round(ts.avgRatio)}   sparkData={mkSpark(Math.round(ts.avgRatio))} sparkColor={C[500]} icon={Target} iconColor={C[600]} iconBg={C[50]}     suffix="%" trend="Per meeting" delay={180} />
          </>
        )}
      </div>

      {/* ── Middle row ──────────────────────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 300px', gap: 18, marginBottom: 18 }}>

        {/* Bar chart */}
        <Card style={{ padding: '20px 22px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
            <div>
              <p style={{ fontSize: 13, fontWeight: 700, color: '#0c1a2e' }}>Weekly Meeting Volume</p>
              <p style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>Meetings held per day</p>
            </div>
            <span style={{ fontSize: 10, fontWeight: 600, padding: '4px 10px', borderRadius: 99, background: C[50], color: C[700] }}>
              This Week
            </span>
          </div>
          {isLoading ? <Skel h={140} /> : (
            <div style={{ height: 140 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={weeklyData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
                  <XAxis dataKey="day" tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} allowDecimals={false} />
                  <Tooltip content={<BarTip />} cursor={{ fill: 'rgba(6,182,212,0.06)' }} />
                  <Bar dataKey="meetings" radius={[6, 6, 0, 0]}>
                    {weeklyData.map((_, i) => <Cell key={i} fill={barColors[i % barColors.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        {/* Task execution */}
        <Card style={{ padding: '20px 22px' }}>
          <p style={{ fontSize: 13, fontWeight: 700, color: '#0c1a2e', marginBottom: 2 }}>Task Execution Overview</p>
          <p style={{ fontSize: 11, color: '#94a3b8', marginBottom: 14 }}>Completion across all meetings</p>
          {isLoading ? (
            <><Skel h={92} w={92} /><div style={{ marginTop: 14 }}><Skel h={40} /></div><div style={{ marginTop: 11 }}><Skel h={40} /></div></>
          ) : (
            <>
              <div style={{ display: 'flex', alignItems: 'center', gap: 18, marginBottom: 18 }}>
                <DonutChart completed={ts.tasksCompleted} total={ts.totalTasks} />
                <div style={{ flex: 1 }}>
                  <p style={{ fontSize: 11, color: '#94a3b8', marginBottom: 3 }}>Overall Progress</p>
                  <p style={{ fontSize: 22, fontWeight: 800, color: '#0c1a2e', letterSpacing: '-.02em' }}>
                    {ts.tasksCompleted}<span style={{ fontSize: 13, color: '#94a3b8', fontWeight: 400 }}>/{ts.totalTasks}</span>
                  </p>
                  <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span style={{ fontSize: 10, padding: '3px 9px', borderRadius: 99, background: '#f0fdf4', color: '#16a34a', fontWeight: 600 }}>{ts.tasksCompleted} done</span>
                    {ts.overdueCount > 0 && (
                      <span style={{ fontSize: 10, padding: '3px 9px', borderRadius: 99, background: '#fef3c7', color: '#d97706', fontWeight: 600 }}>{ts.overdueCount} overdue</span>
                    )}
                  </div>
                </div>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 11 }}>
                <ProgressRow label="Regular Tasks"  done={regularCompleted}      total={regularTasks}     color={C[400]} icon={CheckCircle2} iconColor={C[600]} iconBg={C[50]} />
                <ProgressRow label="Follow-up Tasks" done={ts.followupCompleted} total={ts.followupTasks} color="#a78bfa" icon={Repeat}       iconColor="#7c3aed" iconBg="#faf5ff" />
              </div>
            </>
          )}
        </Card>

        {/* Quick actions */}
        <div>
          <p style={{ fontSize: 13, fontWeight: 700, color: '#0c1a2e', marginBottom: 12 }}>Quick Actions</p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <QuickAction icon={Upload}   title="Upload Recording"  desc="Transcribe audio/video & extract tasks"      accentBg={`linear-gradient(135deg,${C[500]},${C[700]})`} onClick={handleNewMeeting} />
            <QuickAction icon={ListTodo} title="Review Meetings"   desc="View all meetings & approve pending tasks"    accentBg="linear-gradient(135deg,#8b5cf6,#6d28d9)"      onClick={() => navigate('/meetings')} />
            <QuickAction icon={Mail}     title="Send Follow-ups"   desc="Dispatch email notifications to assignees"   accentBg="linear-gradient(135deg,#10b981,#059669)"      onClick={() => navigate('/meetings')} />
          </div>
        </div>
      </div>

      {/* ── Bottom row ──────────────────────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 230px', gap: 18 }}>

        {/* Recent meetings */}
        <Card style={{ padding: '20px 22px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
            <div>
              <p style={{ fontSize: 13, fontWeight: 700, color: '#0c1a2e' }}>Recent Meetings</p>
              <p style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>Latest activity</p>
            </div>
            <button
              onClick={() => navigate('/meetings')}
              style={{ fontSize: 11, fontWeight: 700, color: C[600], background: 'none', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}
            >
              View all <ArrowRight size={11} color={C[600]} />
            </button>
          </div>
          {isLoading ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {Array.from({ length: 4 }).map((_, i) => <Skel key={i} h={44} />)}
            </div>
          ) : recentMeetings.length === 0 ? (
            <p style={{ fontSize: 13, color: '#94a3b8', padding: '16px 0', textAlign: 'center' }}>No meetings yet</p>
          ) : (
            recentMeetings.map(m => <MeetingRow key={m.meeting_id} m={m} />)
          )}
        </Card>

        {/* Right column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>

          {/* Health metrics */}
          <Card style={{ padding: '18px 18px 6px' }}>
            <p style={{ fontSize: 12, fontWeight: 700, color: '#0c1a2e', marginBottom: 14 }}>Health Metrics</p>
            {isLoading ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <Skel h={30} /><Skel h={30} /><Skel h={30} />
              </div>
            ) : (
              <>
                <HealthRow label="On-time Rate"    val={onTimeRate}     color={C[500]} />
                <HealthRow label="Follow-up Rate"  val={followupRate}   color="#a78bfa" />
                <HealthRow label="Resolution Rate" val={resolutionRate} color="#10b981" />
              </>
            )}
          </Card>

          {/* Blocked */}
          <MiniCard
            icon={ShieldAlert}   iconColor="#b91c1c"  iconBg="#fee2e2"
            title="Blocked Tasks" titleColor="#b91c1c"
            value={ts.blockedCount} valueColor="#dc2626"
            sub="Require immediate action" subColor="#ef4444"
            borderColor="#fecaca" bg="#fef2f2"
          />

          {/* Overdue */}
          <MiniCard
            icon={Clock}          iconColor={C[700]}  iconBg={C[100]}
            title="Overdue Tasks" titleColor={C[700]}
            value={ts.overdueCount} valueColor={C[700]}
            sub="Need your attention" subColor={C[600]}
            borderColor={C[200]} bg={C[50]}
          />
        </div>
      </div>
    </div>
  )
}
