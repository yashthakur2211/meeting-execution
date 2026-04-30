import { X, Check, Zap } from 'lucide-react'
import { useUpgradeModal } from '@/context/SubscriptionContext'
import { useSubscription } from '@/hooks/useSubscription'
import type { Plan } from '@/types'

const PLAN_ORDER = ['free', 'pro', 'max', 'teams']

const PLAN_COLORS: Record<string, { accent: string; bg: string; badge: string; badgeTxt: string }> = {
  free:  { accent: '#94a3b8', bg: '#f8fafc', badge: '#f1f5f9', badgeTxt: '#475569' },
  pro:   { accent: '#2563eb', bg: '#eff6ff', badge: '#dbeafe', badgeTxt: '#1d4ed8' },
  max:   { accent: '#7c3aed', bg: '#faf5ff', badge: '#ede9fe', badgeTxt: '#6d28d9' },
  teams: { accent: '#16a34a', bg: '#f0fdf4', badge: '#dcfce7', badgeTxt: '#15803d' },
}

const HIGHLIGHTS: Record<string, string[]> = {
  free:  ['5 meetings / month', '30 min audio', 'AI summary', 'Community support'],
  pro:   ['30 meetings / month', '120 min audio', 'Email follow-ups', 'Key decisions & next steps', 'PDF export', 'Email support 48h'],
  max:   ['100 meetings / month', '240 min audio', 'Everything in Pro', 'Custom templates', 'API access', 'Slack integration', 'Email support 24h'],
  teams: ['50 meetings / month', '240 min audio', 'Shared workspace', 'Admin dashboard', 'RBAC', 'Priority support 12h', 'Min 5 seats'],
}

function cents(n: number) {
  if (n === 0) return 'Free'
  return `$${(n / 100).toFixed(0)}/mo`
}

function PlanCard({ plan, current, onSelect, isUpgrading }: {
  plan: Plan
  current: boolean
  onSelect: () => void
  isUpgrading: boolean
}) {
  const c = PLAN_COLORS[plan.id] ?? PLAN_COLORS.free
  const highlights = HIGHLIGHTS[plan.id] ?? []

  return (
    <div style={{
      flex: '1 1 0',
      minWidth: 160,
      border: `2px solid ${current ? c.accent : '#e2e8f0'}`,
      borderRadius: 14,
      background: current ? c.bg : 'white',
      padding: '18px 16px',
      display: 'flex',
      flexDirection: 'column',
      gap: 12,
      position: 'relative',
      transition: 'border-color .2s',
    }}>
      {current && (
        <div style={{
          position: 'absolute', top: -11, left: '50%', transform: 'translateX(-50%)',
          background: c.accent, color: 'white', fontSize: 10, fontWeight: 700,
          padding: '2px 10px', borderRadius: 999, letterSpacing: '.05em', whiteSpace: 'nowrap',
        }}>
          Current plan
        </div>
      )}

      <div>
        <span style={{
          display: 'inline-block',
          background: c.badge, color: c.badgeTxt,
          fontSize: 10, fontWeight: 700, letterSpacing: '.05em',
          padding: '2px 8px', borderRadius: 999, textTransform: 'uppercase',
          marginBottom: 6,
        }}>
          {plan.display_name}
        </span>
        <p style={{ fontSize: 22, fontWeight: 800, color: '#0c1a2e', margin: 0 }}>
          {cents(plan.price_monthly)}
        </p>
        {plan.price_annual > 0 && (
          <p style={{ fontSize: 10, color: '#94a3b8', marginTop: 2 }}>
            ${(plan.price_annual / 100).toFixed(0)}/yr billed annually
          </p>
        )}
      </div>

      <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: 6, flex: 1 }}>
        {highlights.map((h) => (
          <li key={h} style={{ display: 'flex', gap: 7, alignItems: 'flex-start' }}>
            <Check size={13} color={c.accent} style={{ marginTop: 2, flexShrink: 0 }} />
            <span style={{ fontSize: 12, color: '#374151' }}>{h}</span>
          </li>
        ))}
      </ul>

      {!current && (
        <button
          onClick={onSelect}
          disabled={isUpgrading}
          style={{
            marginTop: 4,
            width: '100%',
            padding: '8px 0',
            borderRadius: 8,
            border: 'none',
            background: c.accent,
            color: 'white',
            fontSize: 12,
            fontWeight: 700,
            cursor: isUpgrading ? 'not-allowed' : 'pointer',
            opacity: isUpgrading ? 0.7 : 1,
          }}
        >
          {isUpgrading ? 'Switching…' : 'Simulate upgrade'}
        </button>
      )}
    </div>
  )
}

export function UpgradeModal() {
  const { isOpen, close, featureHint } = useUpgradeModal()
  const { planId, plans, upgrade, downgrade, isUpgrading } = useSubscription()

  if (!isOpen) return null

  const visiblePlans = plans.filter((p) => PLAN_ORDER.includes(p.id))
    .sort((a, b) => PLAN_ORDER.indexOf(a.id) - PLAN_ORDER.indexOf(b.id))

  const handleSelect = async (plan: Plan) => {
    const currentIdx = PLAN_ORDER.indexOf(planId)
    const newIdx = PLAN_ORDER.indexOf(plan.id)
    if (newIdx >= currentIdx) {
      await upgrade(plan.id)
    } else {
      await downgrade(plan.id)
    }
    close()
  }

  return (
    <div
      style={{
        position: 'fixed', inset: 0, zIndex: 9999,
        background: 'rgba(0,0,0,0.45)', backdropFilter: 'blur(4px)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: 16,
      }}
      onClick={(e) => { if (e.target === e.currentTarget) close() }}
    >
      <div style={{
        background: 'white', borderRadius: 18, width: '100%', maxWidth: 820,
        boxShadow: '0 25px 60px rgba(0,0,0,0.18)',
        overflow: 'hidden',
      }}>

        {/* Header */}
        <div style={{
          padding: '20px 24px 16px',
          borderBottom: '1px solid #f1f5f9',
          display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
        }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
              <div style={{
                width: 28, height: 28, borderRadius: 8,
                background: 'linear-gradient(135deg,#06b6d4,#7c3aed)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}>
                <Zap size={14} color="#fff" />
              </div>
              <h2 style={{ fontSize: 18, fontWeight: 800, color: '#0c1a2e', margin: 0 }}>
                Upgrade your plan
              </h2>
            </div>
            {featureHint && (
              <p style={{ fontSize: 13, color: '#64748b', margin: 0 }}>
                <strong style={{ textTransform: 'capitalize' }}>{featureHint.replace(/_/g, ' ')}</strong> requires a higher plan.
              </p>
            )}
            <div style={{
              marginTop: 8, display: 'inline-flex', alignItems: 'center', gap: 5,
              padding: '3px 10px', borderRadius: 999,
              background: '#fef3c7', border: '1px solid #fde68a',
              fontSize: 11, color: '#92400e', fontWeight: 600,
            }}>
              <span>🧪</span>
              <span>Test mode — no real payment charged</span>
            </div>
          </div>
          <button
            onClick={close}
            style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 4, color: '#94a3b8' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Plans grid */}
        <div style={{ padding: '20px 24px', display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          {visiblePlans.map((plan) => (
            <PlanCard
              key={plan.id}
              plan={plan}
              current={plan.id === planId}
              onSelect={() => handleSelect(plan)}
              isUpgrading={isUpgrading}
            />
          ))}
        </div>

        <div style={{ padding: '0 24px 16px', textAlign: 'center' }}>
          <p style={{ fontSize: 11, color: '#94a3b8', margin: 0 }}>
            Plans are simulated — switch instantly to test features. Stripe integration is Stripe-ready for production.
          </p>
        </div>
      </div>
    </div>
  )
}
