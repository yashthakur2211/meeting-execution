import { clsx } from 'clsx'

type BadgeVariant = 'default' | 'success' | 'warning' | 'danger' | 'info' | 'purple' | 'outline'

interface BadgeProps {
  variant?:  BadgeVariant
  children:  React.ReactNode
  className?: string
  dot?:      boolean
}

const variantClasses: Record<BadgeVariant, string> = {
  default: 'bg-slate-100 text-slate-600',
  success: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20',
  warning: 'bg-amber-50  text-amber-700  ring-1 ring-amber-600/20',
  danger:  'bg-red-50    text-red-700    ring-1 ring-red-600/20',
  info:    'bg-sky-50    text-sky-700    ring-1 ring-sky-600/20',
  purple:  'bg-violet-50 text-violet-700 ring-1 ring-violet-600/20',
  outline: 'border border-slate-200 text-slate-600 bg-white',
}

const dotClasses: Record<BadgeVariant, string> = {
  default: 'bg-slate-400',
  success: 'bg-emerald-500',
  warning: 'bg-amber-500',
  danger:  'bg-red-500',
  info:    'bg-sky-500',
  purple:  'bg-violet-500',
  outline: 'bg-slate-400',
}

export function Badge({ variant = 'default', children, className, dot }: BadgeProps) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium',
        variantClasses[variant],
        className,
      )}
    >
      {dot && <span className={clsx('h-1.5 w-1.5 rounded-full', dotClasses[variant])} />}
      {children}
    </span>
  )
}
