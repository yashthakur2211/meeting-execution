import { useSubscription } from '@/hooks/useSubscription'

const BADGE: Record<string, { bg: string; color: string; label: string }> = {
  free:  { bg: '#f1f5f9', color: '#64748b', label: 'Free'       },
  pro:   { bg: '#eff6ff', color: '#2563eb', label: 'Pro'        },
  max:   { bg: '#faf5ff', color: '#7c3aed', label: 'Max'        },
  teams: { bg: '#f0fdf4', color: '#16a34a', label: 'Teams'      },
  org:   { bg: '#fefce8', color: '#ca8a04', label: 'Enterprise' },
}

interface Props {
  planId?: string
  size?: 'sm' | 'md'
}

export function PlanBadge({ planId, size = 'sm' }: Props) {
  const { planId: currentPlanId } = useSubscription()
  const id = planId ?? currentPlanId
  const badge = BADGE[id] ?? BADGE.free

  return (
    <span style={{
      display: 'inline-flex',
      alignItems: 'center',
      padding: size === 'sm' ? '2px 7px' : '3px 10px',
      borderRadius: 999,
      fontSize: size === 'sm' ? 10 : 12,
      fontWeight: 700,
      letterSpacing: '0.05em',
      textTransform: 'uppercase',
      background: badge.bg,
      color: badge.color,
      border: `1px solid ${badge.color}22`,
      whiteSpace: 'nowrap',
    }}>
      {badge.label}
    </span>
  )
}
