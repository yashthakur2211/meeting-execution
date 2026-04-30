import { useState } from 'react'
import { Check, Zap, CreditCard, BarChart2, AlertCircle, RefreshCw } from 'lucide-react'
import { useSubscription } from '@/hooks/useSubscription'
import { useUpgradeModal } from '@/context/SubscriptionContext'
import { PlanBadge } from '@/components/PlanBadge'
import type { Plan } from '@/types'

// ── Helpers ───────────────────────────────────────────────────────────────────

function fmt(n: number) {
  if (n === -1) return 'Unlimited'
  return n.toLocaleString()
}

function cents(n: number) {
  if (n === 0) return '$0'
  return `$${(n / 100).toFixed(0)}`
}

function pctColor(pct: number) {
  if (pct >= 100) return '#dc2626'
  if (pct >= 80) return '#f97316'
  return '#06b6d4'
}

function UsageBar({ used, limit }: { used: number; limit: number }) {
  if (limit === -1) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <div style={{ flex: 1, height: 6, borderRadius: 999, background: 'linear-gradient(90deg,#06b6d4,#818cf8)' }} />
        <span style={{ fontSize: 12, color: '#06b6d4', fontWeight: 600, whiteSpace: 'nowrap' }}>∞</span>
      </div>
    )
  }
  const pct = Math.min(100, Math.round((used / limit) * 100))
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <div style={{ flex: 1, height: 6, borderRadius: 999, background: '#e2e8f0', overflow: 'hidden' }}>
        <div style={{ height: '100%', width: `${pct}%`, borderRadius: 999, background: pctColor(pct), transition: 'width .4s' }} />
      </div>
      <span style={{ fontSize: 12, color: pctColor(pct), fontWeight: 600, whiteSpace: 'nowrap', minWidth: 40 }}>
        {pct}%
      </span>
    </div>
  )
}

// ── Plan card (billing page version) ─────────────────────────────────────────

const PLAN_ACCENTS: Record<string, string> = {
  free: '#94a3b8', pro: '#2563eb', max: '#7c3aed', teams: '#16a34a', org: '#ca8a04',
}
const PLAN_ORDER = ['free', 'pro', 'max', 'teams', 'org']

const FEATURES_TABLE = [
  { key: 'meetings_per_month',    label: 'Meetings / month',       type: 'limit' as const },
  { key: 'max_audio_minutes',     label: 'Audio minutes',           type: 'limit' as const },
  { key: 'max_tasks_per_meeting', label: 'Tasks per meeting',       type: 'limit' as const },
  { key: 'max_attendees',         label: 'Max attendees',           type: 'limit' as const },
  { key: 'max_file_size_mb',      label: 'Max file size (MB)',      type: 'limit' as const },
  { key: 'storage_days',          label: 'Storage retention (days)', type: 'limit' as const },
  { key: 'feature_email_followups',   label: 'Email follow-ups',    type: 'bool' as const },
  { key: 'feature_ai_summary',        label: 'AI summary',          type: 'bool' as const },
  { key: 'feature_key_decisions',     label: 'Key decisions',       type: 'bool' as const },
  { key: 'feature_next_steps',        label: 'Next steps',          type: 'bool' as const },
  { key: 'feature_export_pdf',        label: 'PDF export',          type: 'bool' as const },
  { key: 'feature_slack_integration', label: 'Slack integration',   type: 'bool' as const },
  { key: 'feature_api_access',        label: 'API access',          type: 'bool' as const },
  { key: 'feature_shared_workspace',  label: 'Shared workspace',    type: 'bool' as const },
  { key: 'feature_sso',               label: 'SSO',                 type: 'bool' as const },
  { key: 'feature_rbac',              label: 'RBAC',                type: 'bool' as const },
  { key: 'feature_audit_logs',        label: 'Audit logs',          type: 'bool' as const },
]

function FeatureRow({ row, plans }: { row: typeof FEATURES_TABLE[number]; plans: Plan[] }) {
  return (
    <tr style={{ borderBottom: '1px solid #f1f5f9' }}>
      <td style={{ padding: '8px 12px', fontSize: 13, color: '#374151' }}>{row.label}</td>
      {plans.map((plan) => {
        const val = (plan as unknown as Record<string, unknown>)[row.key]
        let cell: string | React.ReactNode = '—'
        if (row.type === 'limit') {
          cell = fmt(val as number)
        } else {
          cell = val ? (
            <Check size={14} color="#16a34a" style={{ margin: '0 auto', display: 'block' }} />
          ) : (
            <span style={{ color: '#cbd5e1', fontSize: 12, display: 'block', textAlign: 'center' }}>—</span>
          )
        }
        return (
          <td key={plan.id} style={{ padding: '8px 12px', textAlign: 'center', fontSize: 13, color: '#374151' }}>
            {cell}
          </td>
        )
      })}
    </tr>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function BillingPage() {
  const { plan, sub, usage, plans, planId, upgrade, downgrade, isUpgrading, isLoading, refetch } = useSubscription()
  const { open } = useUpgradeModal()
  const [switching, setSwitching] = useState<string | null>(null)

  const visiblePlans = plans
    .filter((p) => PLAN_ORDER.includes(p.id))
    .sort((a, b) => PLAN_ORDER.indexOf(a.id) - PLAN_ORDER.indexOf(b.id))

  const handleSwitch = async (targetPlanId: string) => {
    setSwitching(targetPlanId)
    try {
      const currentIdx = PLAN_ORDER.indexOf(planId)
      const newIdx = PLAN_ORDER.indexOf(targetPlanId)
      if (newIdx >= currentIdx) {
        await upgrade(targetPlanId)
      } else {
        await downgrade(targetPlanId)
      }
    } finally {
      setSwitching(null)
    }
  }

  const periodStart = usage?.period_start
    ? new Date(usage.period_start).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    : '—'
  const periodEnd = usage?.period_end
    ? new Date(usage.period_end).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
    : '—'

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1100, margin: '0 auto' }}>

      {/* ── Header ──────────────────────────────────────────────────────────── */}
      <div style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
          <div style={{
            width: 32, height: 32, borderRadius: 9,
            background: 'linear-gradient(135deg,#06b6d4,#7c3aed)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}>
            <CreditCard size={15} color="#fff" />
          </div>
          <h1 style={{ fontSize: 22, fontWeight: 800, color: '#0c1a2e', margin: 0 }}>Billing & Plans</h1>
        </div>
        <p style={{ fontSize: 14, color: '#64748b', margin: 0 }}>
          Manage your subscription. All upgrades are simulated — no real payment is charged.
        </p>
      </div>

      {/* ── Test mode banner ─────────────────────────────────────────────────── */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 10,
        padding: '10px 16px', borderRadius: 10,
        background: '#fef3c7', border: '1px solid #fde68a',
        marginBottom: 24, fontSize: 13, color: '#92400e',
      }}>
        <AlertCircle size={15} color="#d97706" style={{ flexShrink: 0 }} />
        <span>
          <strong>Test mode active.</strong> Plan upgrades are instant simulations. Stripe billing will be wired when the platform launches.
        </span>
      </div>

      {/* ── Current plan card ─────────────────────────────────────────────────── */}
      {!isLoading && plan && sub && (
        <div style={{
          background: 'white', border: '1px solid #e2e8f0', borderRadius: 14,
          padding: '20px 24px', marginBottom: 24,
          boxShadow: '0 1px 4px rgba(0,0,0,0.04)',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                <Zap size={14} color={PLAN_ACCENTS[planId] ?? '#64748b'} />
                <span style={{ fontSize: 13, fontWeight: 700, color: '#374151' }}>Current plan</span>
                <PlanBadge size="md" />
              </div>
              <p style={{ fontSize: 14, color: '#64748b', margin: 0 }}>
                Billing period: <strong>{periodStart} – {periodEnd}</strong>
              </p>
              <p style={{ fontSize: 13, color: '#94a3b8', marginTop: 4 }}>
                {sub.billing_cycle === 'mock' ? 'Simulated subscription · No charge' : `Billed ${sub.billing_cycle}`}
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                onClick={() => refetch()}
                title="Refresh"
                style={{
                  display: 'flex', alignItems: 'center', gap: 5,
                  padding: '7px 12px', borderRadius: 8,
                  border: '1px solid #e2e8f0', background: 'white',
                  fontSize: 12, fontWeight: 600, color: '#64748b', cursor: 'pointer',
                }}
              >
                <RefreshCw size={12} /> Refresh
              </button>
              <button
                onClick={() => open()}
                style={{
                  display: 'flex', alignItems: 'center', gap: 5,
                  padding: '7px 14px', borderRadius: 8,
                  border: 'none',
                  background: 'linear-gradient(135deg,#06b6d4,#7c3aed)',
                  fontSize: 12, fontWeight: 700, color: 'white', cursor: 'pointer',
                }}
              >
                <Zap size={12} /> Upgrade
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Usage summary ─────────────────────────────────────────────────────── */}
      {usage && plan && (
        <div style={{
          background: 'white', border: '1px solid #e2e8f0', borderRadius: 14,
          padding: '20px 24px', marginBottom: 24,
          boxShadow: '0 1px 4px rgba(0,0,0,0.04)',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
            <BarChart2 size={14} color="#0891b2" />
            <span style={{ fontSize: 14, fontWeight: 700, color: '#0c1a2e' }}>This month's usage</span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 16 }}>
            {[
              { label: 'Meetings', used: usage.meetings_used, limit: plan.meetings_per_month },
              { label: 'Audio minutes', used: usage.audio_minutes_used, limit: plan.max_audio_minutes },
              { label: 'Tasks created', used: usage.tasks_created, limit: plan.max_tasks_per_meeting },
              { label: 'Emails sent', used: usage.emails_sent, limit: -1 },
            ].map(({ label, used, limit }) => (
              <div key={label}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <span style={{ fontSize: 12, color: '#64748b', fontWeight: 500 }}>{label}</span>
                  <span style={{ fontSize: 12, color: '#374151', fontWeight: 700 }}>
                    {used} {limit !== -1 ? `/ ${limit}` : ''}
                  </span>
                </div>
                <UsageBar used={used} limit={limit} />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Plan comparison table ─────────────────────────────────────────────── */}
      <div style={{
        background: 'white', border: '1px solid #e2e8f0', borderRadius: 14,
        overflow: 'hidden',
        boxShadow: '0 1px 4px rgba(0,0,0,0.04)',
      }}>
        <div style={{ padding: '16px 20px', borderBottom: '1px solid #f1f5f9' }}>
          <h2 style={{ fontSize: 16, fontWeight: 800, color: '#0c1a2e', margin: 0 }}>Compare plans</h2>
          <p style={{ fontSize: 13, color: '#64748b', marginTop: 4, marginBottom: 0 }}>
            Click "Simulate upgrade" to switch plans instantly.
          </p>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '2px solid #f1f5f9' }}>
                <th style={{ padding: '12px 12px', textAlign: 'left', fontSize: 13, fontWeight: 700, color: '#374151', minWidth: 160 }}>
                  Feature
                </th>
                {visiblePlans.map((p) => (
                  <th key={p.id} style={{
                    padding: '12px 12px', textAlign: 'center', fontSize: 13, minWidth: 120,
                    background: p.id === planId ? '#f8fafc' : 'transparent',
                    borderBottom: p.id === planId ? `3px solid ${PLAN_ACCENTS[p.id]}` : undefined,
                  }}>
                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
                      <span style={{ fontWeight: 800, color: '#0c1a2e' }}>{p.display_name}</span>
                      <span style={{ fontWeight: 700, color: PLAN_ACCENTS[p.id] ?? '#94a3b8', fontSize: 14 }}>
                        {cents(p.price_monthly)}{p.price_monthly > 0 ? '/mo' : ''}
                      </span>
                      {p.id === planId ? (
                        <span style={{
                          fontSize: 10, fontWeight: 700, padding: '2px 8px', borderRadius: 999,
                          background: PLAN_ACCENTS[p.id] + '22', color: PLAN_ACCENTS[p.id],
                          textTransform: 'uppercase', letterSpacing: '.04em',
                        }}>
                          Current
                        </span>
                      ) : (
                        <button
                          onClick={() => handleSwitch(p.id)}
                          disabled={isUpgrading || switching === p.id}
                          style={{
                            fontSize: 10, fontWeight: 700, padding: '3px 10px', borderRadius: 999,
                            background: PLAN_ACCENTS[p.id], color: 'white', border: 'none',
                            cursor: isUpgrading ? 'not-allowed' : 'pointer',
                            opacity: switching === p.id ? 0.7 : 1,
                          }}
                        >
                          {switching === p.id ? '…' : 'Simulate'}
                        </button>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {FEATURES_TABLE.map((row) => (
                <FeatureRow key={row.key} row={row} plans={visiblePlans} />
              ))}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  )
}
