import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Zap, LayoutDashboard, Calendar, Settings, LogOut } from 'lucide-react'
import { useAuthStore } from '@/store/authStore'
import { queryClient } from '@/lib/queryClient'
import { meetingsApi } from '@/lib/api'

const SB = {
  text:          '#94d8ea',
  activeText:    '#ffffff',
  activeBg:      'rgba(6,182,212,0.18)',
  activeBorder:  '#06b6d4',
  hoverBg:       'rgba(255,255,255,0.06)',
  accent:        '#67e8f9',
}

type NavItemProps = {
  to: string
  label: string
  icon: React.ElementType
  disabled?: boolean
}

function SidebarNavItem({ to, label, icon: Icon, disabled }: NavItemProps) {
  const [hovered, setHovered] = useState(false)

  if (disabled) {
    return (
      <div style={{
        display: 'flex', alignItems: 'center', gap: 10,
        padding: '9px 12px', borderRadius: 10,
        color: SB.text, opacity: 0.4, cursor: 'not-allowed',
        borderLeft: '3px solid transparent',
      }}>
        <Icon size={15} color={SB.text} />
        <span style={{ fontSize: 13, fontWeight: 500 }}>{label}</span>
      </div>
    )
  }

  return (
    <NavLink to={to} style={{ textDecoration: 'none' }}>
      {({ isActive }) => (
        <div
          onMouseEnter={() => setHovered(true)}
          onMouseLeave={() => setHovered(false)}
          style={{
            display: 'flex', alignItems: 'center', gap: 10,
            padding: '9px 12px', borderRadius: 10, cursor: 'pointer',
            background: isActive ? SB.activeBg : hovered ? SB.hoverBg : 'transparent',
            borderLeft: `3px solid ${isActive ? SB.activeBorder : 'transparent'}`,
            color: isActive ? SB.activeText : SB.text,
            transition: 'all .15s',
          }}
        >
          <Icon size={15} color={isActive ? '#fff' : SB.text} />
          <span style={{ fontSize: 13, fontWeight: isActive ? 700 : 500 }}>{label}</span>
        </div>
      )}
    </NavLink>
  )
}

export function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

  const { data: statsData } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: () => meetingsApi.stats(),
    select: (res) => res.data,
    staleTime: 60_000,
  })

  const weeklyMeetings: number[] = statsData?.weekly_meetings ?? [0, 0, 0, 0, 0, 0, 0]
  const thisWeekMeetings = weeklyMeetings.reduce((a: number, b: number) => a + b, 0)
  const donePct = Math.round(statsData?.avg_completion_ratio ?? 0)
  const totalTasks = statsData?.total_tasks ?? 0

  const handleLogout = () => {
    logout()
    queryClient.clear()
    navigate('/')
  }

  const initials = user?.name
    ?.split(' ')
    .slice(0, 2)
    .map((n) => n[0])
    .join('')
    .toUpperCase() ?? '?'

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>

      {/* ── Sidebar ────────────────────────────────────────────────── */}
      <aside style={{
        width: 220, flexShrink: 0, display: 'flex', flexDirection: 'column',
        background: 'linear-gradient(180deg,#0c1a2e 0%,#0e2340 100%)',
        borderRight: '1px solid rgba(255,255,255,0.07)',
      }}>

        {/* Logo */}
        <Link to="/dashboard" style={{ textDecoration: 'none' }}>
          <div style={{
            height: 56, display: 'flex', alignItems: 'center', gap: 10, padding: '0 16px',
            borderBottom: '1px solid rgba(255,255,255,0.08)', cursor: 'pointer',
          }}>
            <div style={{
              width: 30, height: 30, borderRadius: 9, flexShrink: 0,
              background: 'linear-gradient(135deg,#06b6d4,#0e7490)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 14px rgba(6,182,212,0.45)',
            }}>
              <Zap size={14} color="#fff" />
            </div>
            <span style={{ fontSize: 14, fontWeight: 800, color: '#fff', letterSpacing: '-0.01em' }}>
              MeetExec
            </span>
          </div>
        </Link>

        {/* Section label */}
        <div style={{ padding: '20px 16px 6px' }}>
          <span style={{
            fontSize: 9, fontWeight: 700, textTransform: 'uppercase',
            letterSpacing: '.1em', color: 'rgba(255,255,255,0.28)',
          }}>
            Workspace
          </span>
        </div>

        {/* Navigation */}
        <nav style={{ flex: 1, padding: '4px 8px', display: 'flex', flexDirection: 'column', gap: 2 }}>
          <SidebarNavItem to="/dashboard" label="Dashboard" icon={LayoutDashboard} />
          <SidebarNavItem to="/meetings"  label="Meetings"  icon={Calendar} />
          <SidebarNavItem to="/settings"  label="Settings"  icon={Settings} disabled />
        </nav>

        {/* This Week strip */}
        <div style={{
          margin: '0 10px 12px',
          background: 'rgba(255,255,255,0.07)',
          borderRadius: 12, padding: '12px 14px',
        }}>
          <p style={{
            fontSize: 9, color: 'rgba(255,255,255,0.35)', fontWeight: 700,
            marginBottom: 10, textTransform: 'uppercase', letterSpacing: '.08em',
          }}>
            This Week
          </p>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            {([
              [String(thisWeekMeetings), 'Meetings'],
              [String(totalTasks),       'Tasks'],
              [`${donePct}%`,            'Done'],
            ] as [string, string][]).map(([v, l], i) => (
              <div key={l} style={{ textAlign: 'center' }}>
                <p style={{ fontSize: 17, fontWeight: 800, color: i === 2 ? '#67e8f9' : '#fff' }}>{v}</p>
                <p style={{ fontSize: 9, color: 'rgba(255,255,255,0.35)', fontWeight: 500, marginTop: 1 }}>{l}</p>
              </div>
            ))}
          </div>
        </div>

        {/* User section */}
        <div style={{
          borderTop: '1px solid rgba(255,255,255,0.08)',
          padding: '12px 14px',
          display: 'flex', alignItems: 'center', gap: 10,
        }}>
          <div style={{
            width: 30, height: 30, borderRadius: '50%', flexShrink: 0,
            background: 'linear-gradient(135deg,#06b6d4,#0e7490)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 11, fontWeight: 800, color: '#fff', letterSpacing: '-0.02em',
          }}>
            {initials}
          </div>
          <div style={{ minWidth: 0, flex: 1 }}>
            <p style={{
              fontSize: 12, fontWeight: 700, color: '#fff',
              overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            }}>
              {user?.name}
            </p>
            <p style={{ fontSize: 10, color: 'rgba(255,255,255,0.38)', textTransform: 'capitalize' }}>
              {user?.role ?? 'Member'}
            </p>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 4, flexShrink: 0 }}
          >
            <LogOut size={13} color="rgba(255,255,255,0.3)" />
          </button>
        </div>
      </aside>

      {/* ── Main content ───────────────────────────────────────────── */}
      <main style={{ flex: 1, overflowY: 'auto', background: '#f0f9ff' }}>
        <Outlet />
      </main>
    </div>
  )
}
