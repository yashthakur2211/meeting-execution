import { useSubscription } from '@/hooks/useSubscription'
import { useUpgradeModal } from '@/context/SubscriptionContext'
import { PlanBadge } from './PlanBadge'

function barColor(pct: number) {
  if (pct >= 100) return '#dc2626'
  if (pct >= 80)  return '#f97316'
  if (pct >= 60)  return '#eab308'
  return '#06b6d4'
}

interface MeterBarProps {
  label: string
  used: number
  limit: number
  pct: number
}

function MeterBar({ label, used, limit, pct }: MeterBarProps) {
  const color = barColor(pct)
  const isUnlimited = limit === -1

  return (
    <div style={{ marginBottom: 10 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
        <span style={{ fontSize: 11, color: '#64748b', fontWeight: 500 }}>{label}</span>
        <span style={{ fontSize: 11, color: '#475569', fontWeight: 600 }}>
          {isUnlimited ? `${used} / ∞` : `${used} / ${limit}`}
        </span>
      </div>
      {!isUnlimited && (
        <div style={{ height: 4, borderRadius: 999, background: '#e2e8f0', overflow: 'hidden' }}>
          <div style={{
            height: '100%',
            width: `${Math.min(100, pct)}%`,
            borderRadius: 999,
            background: color,
            transition: 'width 0.4s ease',
          }} />
        </div>
      )}
      {isUnlimited && (
        <div style={{ height: 4, borderRadius: 999, background: 'linear-gradient(90deg,#06b6d4,#818cf8)' }} />
      )}
    </div>
  )
}

export function UsageMeter() {
  const {
    meetingsUsed, meetingsLimit, meetingsPct,
    audioUsed, audioLimit, audioPct,
    tasksUsed, tasksLimit, tasksPct,
    isLoading,
  } = useSubscription()
  const { open } = useUpgradeModal()

  if (isLoading) return null

  return (
    <div style={{
      margin: '0 10px 10px',
      background: '#f8fafc',
      border: '1px solid #e2e8f0',
      borderRadius: 12,
      padding: '11px 14px',
      flexShrink: 0,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <span style={{ fontSize: 9, color: '#94a3b8', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.08em' }}>
          Usage
        </span>
        <PlanBadge />
      </div>

      <MeterBar
        label="Meetings"
        used={meetingsUsed}
        limit={meetingsLimit}
        pct={meetingsPct}
      />
      <MeterBar
        label="Audio mins"
        used={audioUsed}
        limit={audioLimit}
        pct={audioPct}
      />
      <MeterBar
        label="Tasks"
        used={tasksUsed}
        limit={tasksLimit}
        pct={tasksPct}
      />

      <button
        onClick={() => open()}
        style={{
          marginTop: 4,
          width: '100%',
          padding: '5px 0',
          borderRadius: 7,
          border: '1px solid #e2e8f0',
          background: 'white',
          fontSize: 11,
          fontWeight: 600,
          color: '#0891b2',
          cursor: 'pointer',
          transition: 'background .15s',
        }}
        onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = '#ecfeff' }}
        onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'white' }}
      >
        Upgrade plan
      </button>
    </div>
  )
}
