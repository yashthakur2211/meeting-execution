import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Zap, LayoutDashboard, Calendar, Settings, LogOut } from 'lucide-react'
import { clsx } from 'clsx'
import { useAuthStore } from '@/store/authStore'
import { queryClient } from '@/lib/queryClient'

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/meetings',  label: 'Meetings',  icon: Calendar },
  { to: '/settings',  label: 'Settings',  icon: Settings, disabled: true },
]

export function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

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
    <div className="flex h-screen overflow-hidden bg-app-bg">
      {/* ── Sidebar ──────────────────────────────────────────────────────────── */}
      <aside
        className="flex w-56 shrink-0 flex-col bg-app-overlay border-r border-app-border"
      >
        {/* Logo */}
        <Link
          to="/dashboard"
          className="flex h-14 items-center gap-2.5 px-4 hover:opacity-90 transition-opacity border-b border-app-border"
        >
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 shadow-glow-sm">
            <Zap size={15} className="text-white" />
          </div>
          <span className="text-sm font-bold tracking-tight text-tx-primary">MeetExec</span>
        </Link>

        {/* Section label */}
        <div className="px-4 pt-5 pb-1">
          <span className="text-[10px] font-semibold uppercase tracking-widest text-tx-disabled">Workspace</span>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-0.5 px-2 pb-3">
          {navItems.map(({ to, label, icon: Icon, disabled }) => (
            disabled ? (
              <div
                key={to}
                className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-tx-disabled opacity-40 cursor-not-allowed select-none"
              >
                <Icon size={16} className="shrink-0" />
                {label}
              </div>
            ) : (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  clsx(
                    'group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-all duration-150',
                    isActive
                      ? 'bg-app-active text-tx-primary border-l-2 border-brand-500'
                      : 'text-tx-body hover:bg-app-hover hover:text-tx-primary border-l-2 border-transparent',
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      size={16}
                      className={clsx(
                        'shrink-0 transition-colors',
                        isActive ? 'text-brand-600' : 'text-tx-muted group-hover:text-tx-body',
                      )}
                    />
                    {label}
                  </>
                )}
              </NavLink>
            )
          ))}
        </nav>

        {/* User section */}
        <div className="p-3 border-t border-app-border">
          <div className="mb-1 flex items-center gap-2.5 rounded-lg px-2 py-1.5">
            <motion.div
              whileHover={{ scale: 1.05 }}
              className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white shadow-sm"
            >
              {initials}
            </motion.div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-tx-primary">{user?.name}</p>
              <p className="truncate text-xs capitalize text-tx-muted">{user?.role ?? 'organizer'}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="group flex w-full items-center gap-2.5 rounded-lg px-3 py-1.5 text-xs text-tx-muted transition-all duration-150 hover:bg-red-500/10 hover:text-red-400"
          >
            <LogOut size={13} className="group-hover:text-red-400" />
            Sign out
          </button>
        </div>
      </aside>

      {/* ── Main content ─────────────────────────────────────────────────────── */}
      <main className="flex-1 overflow-y-auto bg-app-bg">
        <Outlet />
      </main>
    </div>
  )
}
