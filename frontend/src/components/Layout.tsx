import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
<<<<<<< HEAD
  Zap, LayoutDashboard, Calendar, CalendarDays, CreditCard, LogOut,
=======
  Zap, LayoutDashboard, Calendar, Settings, LogOut,
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6
  ChevronLeft, ChevronRight,
} from 'lucide-react'
import { useAuthStore } from '@/store/authStore'
import { queryClient } from '@/lib/queryClient'
import { meetingsApi } from '@/lib/api'
import { UsageMeter } from './UsageMeter'
import { QuotaWarningBanner } from './QuotaWarningBanner'

// ── Light-mode sidebar tokens ────────────────────────────────────────────────
const SB = {
  bg:           '#ffffff',
  border:       '#e2e8f0',
  text:         '#64748b',
  textHover:    '#1e293b',
  activeText:   '#0891b2',
  activeBg:     '#ecfeff',
  activeBorder: '#06b6d4',
  hoverBg:      '#f8fafc',
  labelText:    '#94a3b8',
  stripBg:      '#f8fafc',
  stripBorder:  '#e2e8f0',
}

const EXPANDED_W = 220
const COLLAPSED_W = 64

// ── Nav item ─────────────────────────────────────────────────────────────────
type NavItemProps = {
  to: string
  label: string
  icon: React.ElementType
  disabled?: boolean
  collapsed: boolean
}

function SidebarNavItem({ to, label, icon: Icon, disabled, collapsed }: NavItemProps) {
  const [hovered, setHovered] = useState(false)

  const base: React.CSSProperties = {
    display: 'flex',
    alignItems: 'center',
    justifyContent: collapsed ? 'center' : 'flex-start',
    gap: collapsed ? 0 : 10,
    padding: collapsed ? '10px 0' : '9px 12px',
    borderRadius: 10,
    transition: 'background .15s, color .15s',
    width: '100%',
    boxSizing: 'border-box',
  }

  if (disabled) {
    return (
      <div
        title={label}
        style={{ ...base, opacity: 0.35, cursor: 'not-allowed' }}
      >
        <Icon size={16} color={SB.text} />
        {!collapsed && (
          <span style={{ fontSize: 13, fontWeight: 500, color: SB.text, whiteSpace: 'nowrap', overflow: 'hidden' }}>
            {label}
          </span>
        )}
      </div>
    )
  }

  return (
    <NavLink to={to} style={{ textDecoration: 'none' }} title={collapsed ? label : undefined}>
      {({ isActive }) => (
        <div
          onMouseEnter={() => setHovered(true)}
          onMouseLeave={() => setHovered(false)}
          style={{
            ...base,
            cursor: 'pointer',
            background: isActive ? SB.activeBg : hovered ? SB.hoverBg : 'transparent',
            borderLeft: collapsed ? 'none' : `3px solid ${isActive ? SB.activeBorder : 'transparent'}`,
          }}
        >
          <Icon
            size={16}
            color={isActive ? SB.activeText : hovered ? SB.textHover : SB.text}
          />
          {!collapsed && (
            <span style={{
              fontSize: 13,
              fontWeight: isActive ? 700 : 500,
              color: isActive ? SB.activeText : hovered ? SB.textHover : SB.text,
              whiteSpace: 'nowrap',
              overflow: 'hidden',
            }}>
              {label}
            </span>
          )}
        </div>
      )}
    </NavLink>
  )
}

// ── Layout ────────────────────────────────────────────────────────────────────
export function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(false)

  const { data: statsData } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn:  () => meetingsApi.stats(),
    select:   (res) => res.data,
    staleTime: 60_000,
  })

  const weeklyMeetings: number[] = statsData?.weekly_meetings ?? [0, 0, 0, 0, 0, 0, 0]
  const thisWeekMeetings = weeklyMeetings.reduce((a: number, b: number) => a + b, 0)
  const donePct   = Math.round(statsData?.avg_completion_ratio ?? 0)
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

  const sidebarW = collapsed ? COLLAPSED_W : EXPANDED_W

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>

      {/* ── Sidebar ──────────────────────────────────────────────────── */}
      <aside style={{
        width: sidebarW,
        flexShrink: 0,
        display: 'flex',
        flexDirection: 'column',
        background: SB.bg,
        borderRight: `1px solid ${SB.border}`,
        overflow: 'hidden',
        transition: 'width 0.25s ease',
      }}>

        {/* Logo */}
        <Link to="/dashboard" style={{ textDecoration: 'none', flexShrink: 0 }}>
          <div style={{
            height: 56,
            display: 'flex',
            alignItems: 'center',
            justifyContent: collapsed ? 'center' : 'flex-start',
            gap: 10,
            padding: collapsed ? 0 : '0 16px',
            borderBottom: `1px solid ${SB.border}`,
            cursor: 'pointer',
          }}>
            <div style={{
              width: 30, height: 30, borderRadius: 9, flexShrink: 0,
              background: 'linear-gradient(135deg,#06b6d4,#0e7490)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 2px 8px rgba(6,182,212,0.3)',
            }}>
              <Zap size={14} color="#fff" />
            </div>
            {!collapsed && (
              <span style={{ fontSize: 14, fontWeight: 800, color: '#0c1a2e', letterSpacing: '-0.01em', whiteSpace: 'nowrap' }}>
                MeetExec
              </span>
            )}
          </div>
        </Link>

        {/* Section label */}
        {!collapsed && (
          <div style={{ padding: '16px 16px 4px', flexShrink: 0 }}>
            <span style={{
              fontSize: 9, fontWeight: 700, textTransform: 'uppercase',
              letterSpacing: '.1em', color: SB.labelText,
            }}>
              Workspace
            </span>
          </div>
        )}

        {/* Navigation */}
        <nav style={{
          flex: 1,
          padding: collapsed ? '8px 8px' : '4px 8px',
          display: 'flex',
          flexDirection: 'column',
          gap: 2,
        }}>
          {collapsed && <div style={{ height: 8 }} />}
<<<<<<< HEAD
          <SidebarNavItem to="/dashboard"       label="Dashboard" icon={LayoutDashboard} collapsed={collapsed} />
          <SidebarNavItem to="/meetings"        label="Meetings"  icon={Calendar}       collapsed={collapsed} />
          <SidebarNavItem to="/calendar"        label="Calendar"  icon={CalendarDays}   collapsed={collapsed} />
          <SidebarNavItem to="/settings/billing" label="Billing"  icon={CreditCard}     collapsed={collapsed} />
=======
          <SidebarNavItem to="/dashboard" label="Dashboard" icon={LayoutDashboard} collapsed={collapsed} />
          <SidebarNavItem to="/meetings"  label="Meetings"  icon={Calendar}         collapsed={collapsed} />
          <SidebarNavItem to="/settings"  label="Settings"  icon={Settings}         collapsed={collapsed} disabled />
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6
        </nav>

        {/* Usage meter — hidden when collapsed */}
        {!collapsed && <UsageMeter />}

        {/* This Week strip — hidden when collapsed */}
        {!collapsed && (
          <div style={{
            margin: '0 10px 10px',
            background: SB.stripBg,
            border: `1px solid ${SB.stripBorder}`,
            borderRadius: 12, padding: '11px 14px', flexShrink: 0,
          }}>
            <p style={{
              fontSize: 9, color: SB.labelText, fontWeight: 700,
              marginBottom: 8, textTransform: 'uppercase', letterSpacing: '.08em',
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
                  <p style={{ fontSize: 16, fontWeight: 800, color: i === 2 ? '#0891b2' : '#0c1a2e' }}>{v}</p>
                  <p style={{ fontSize: 9, color: SB.labelText, fontWeight: 500, marginTop: 1 }}>{l}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* User section */}
        <div style={{
          borderTop: `1px solid ${SB.border}`,
          padding: collapsed ? '10px 0' : '10px 12px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: collapsed ? 'center' : 'flex-start',
          gap: 8,
          flexShrink: 0,
        }}>
          <div
            title={collapsed ? `${user?.name}\n${user?.role ?? 'Member'}` : undefined}
            style={{
              width: 28, height: 28, borderRadius: '50%', flexShrink: 0,
              background: 'linear-gradient(135deg,#06b6d4,#0e7490)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: 10, fontWeight: 800, color: '#fff', letterSpacing: '-0.02em',
              cursor: 'default',
            }}
          >
            {initials}
          </div>
          {!collapsed && (
            <>
              <div style={{ minWidth: 0, flex: 1 }}>
                <p style={{
                  fontSize: 12, fontWeight: 700, color: '#0c1a2e',
                  overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                }}>
                  {user?.name}
                </p>
                <p style={{ fontSize: 10, color: SB.labelText, textTransform: 'capitalize' }}>
                  {user?.role ?? 'Member'}
                </p>
              </div>
              <button
                onClick={handleLogout}
                title="Sign out"
                style={{
                  background: 'none', border: 'none', cursor: 'pointer',
                  padding: 4, borderRadius: 6, flexShrink: 0,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  color: SB.text,
                }}
                onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = '#fee2e2'; (e.currentTarget as HTMLButtonElement).style.color = '#dc2626' }}
                onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'none'; (e.currentTarget as HTMLButtonElement).style.color = SB.text }}
              >
                <LogOut size={13} />
              </button>
            </>
          )}
        </div>

        {/* Collapse toggle */}
        <button
          onClick={() => setCollapsed(c => !c)}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          style={{
            flexShrink: 0,
            display: 'flex',
            alignItems: 'center',
            justifyContent: collapsed ? 'center' : 'flex-start',
            gap: 8,
            padding: collapsed ? '10px 0' : '10px 14px',
            borderTop: `1px solid ${SB.border}`,
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            width: '100%',
            color: SB.text,
            fontSize: 12,
            fontWeight: 500,
            transition: 'background .15s',
          }}
          onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = SB.hoverBg }}
          onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'none' }}
        >
          {collapsed
            ? <ChevronRight size={15} color={SB.text} />
            : <><ChevronLeft size={15} color={SB.text} /><span style={{ whiteSpace: 'nowrap' }}>Collapse</span></>
          }
        </button>
      </aside>

      {/* ── Main content ───────────────────────────────────────────── */}
      <main style={{ flex: 1, overflowY: 'auto', background: '#f0f9ff', display: 'flex', flexDirection: 'column' }}>
        <QuotaWarningBanner />
        <div style={{ flex: 1 }}>
          <Outlet />
        </div>
      </main>
    </div>
  )
}
