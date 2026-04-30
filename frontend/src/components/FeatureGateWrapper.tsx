import type { ReactNode } from 'react'
import { Lock } from 'lucide-react'
import { useFeatureAccess } from '@/hooks/useFeatureAccess'

interface Props {
  feature: string
  children: ReactNode
  label?: string
}

export function FeatureGateWrapper({ feature, children, label }: Props) {
  const { allowed, requireFeature } = useFeatureAccess(feature)

  if (allowed) return <>{children}</>

  return (
    <div style={{ position: 'relative', display: 'inline-block', width: '100%' }}>
      <div style={{ filter: 'blur(3px)', pointerEvents: 'none', userSelect: 'none' }}>
        {children}
      </div>
      <div
        onClick={requireFeature}
        style={{
          position: 'absolute', inset: 0,
          display: 'flex', flexDirection: 'column',
          alignItems: 'center', justifyContent: 'center',
          background: 'rgba(255,255,255,0.7)',
          backdropFilter: 'blur(2px)',
          cursor: 'pointer',
          borderRadius: 8,
          gap: 6,
        }}
      >
        <div style={{
          width: 32, height: 32, borderRadius: '50%',
          background: 'linear-gradient(135deg,#06b6d4,#7c3aed)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <Lock size={14} color="#fff" />
        </div>
        <span style={{ fontSize: 12, fontWeight: 700, color: '#1e293b' }}>
          {label ?? 'Upgrade to unlock'}
        </span>
        <span style={{ fontSize: 11, color: '#64748b' }}>Click to see plans</span>
      </div>
    </div>
  )
}
