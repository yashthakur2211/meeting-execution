import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { calendarApi } from '@/lib/api'
import type { CalendarAuthUrlResponse } from '@/types'

interface Props {
  onClose: () => void
}

const PROVIDER_META = {
  google: {
    label: 'Google Calendar',
    sub: 'Sync events from Google Calendar & Google Meet',
    icon: (
      <svg viewBox="0 0 24 24" width={22} height={22}>
        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" />
        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
      </svg>
    ),
    color: '#4285F4',
    bg: '#f0f7ff',
    border: '#bfdbfe',
  },
  microsoft: {
    label: 'Microsoft Calendar',
    sub: 'Sync events from Outlook & Microsoft Teams',
    icon: (
      <svg viewBox="0 0 24 24" width={22} height={22}>
        <path fill="#F25022" d="M1 1h10.5v10.5H1z" />
        <path fill="#7FBA00" d="M12.5 1H23v10.5H12.5z" />
        <path fill="#00A4EF" d="M1 12.5h10.5V23H1z" />
        <path fill="#FFB900" d="M12.5 12.5H23V23H12.5z" />
      </svg>
    ),
    color: '#0078d4',
    bg: '#eff6ff',
    border: '#bfdbfe',
  },
} as const

type Provider = keyof typeof PROVIDER_META

function ProviderButton({
  provider,
  onConnect,
  loading,
}: {
  provider: Provider
  onConnect: (provider: Provider) => void
  loading: boolean
}) {
  const [hov, setHov] = useState(false)
  const meta = PROVIDER_META[provider]

  return (
    <button
      onClick={() => onConnect(provider)}
      disabled={loading}
      onMouseEnter={() => setHov(true)}
      onMouseLeave={() => setHov(false)}
      style={{
        width: '100%',
        display: 'flex',
        alignItems: 'center',
        gap: 14,
        padding: '16px 18px',
        borderRadius: 14,
        border: `1.5px solid ${hov ? meta.color : meta.border}`,
        background: hov ? meta.bg : '#fff',
        cursor: loading ? 'not-allowed' : 'pointer',
        transition: 'all .18s',
        opacity: loading ? 0.7 : 1,
        transform: hov && !loading ? 'translateY(-1px)' : 'none',
        boxShadow: hov && !loading ? `0 4px 14px ${meta.color}22` : 'none',
        textAlign: 'left',
      }}
    >
      <div style={{
        width: 44, height: 44, borderRadius: 12,
        background: '#fff', border: `1px solid ${meta.border}`,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        flexShrink: 0, boxShadow: '0 1px 4px rgba(0,0,0,.06)',
      }}>
        {meta.icon}
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <p style={{ fontSize: 14, fontWeight: 700, color: '#0c1a2e', marginBottom: 2 }}>
          {meta.label}
        </p>
        <p style={{ fontSize: 12, color: '#64748b', lineHeight: 1.4 }}>{meta.sub}</p>
      </div>
      {loading ? (
        <div style={{
          width: 16, height: 16, borderRadius: '50%',
          border: `2px solid ${meta.color}40`, borderTopColor: meta.color,
          animation: 'spin .7s linear infinite', flexShrink: 0,
        }} />
      ) : (
        <svg width={14} height={14} fill="none" viewBox="0 0 24 24" stroke={meta.color} strokeWidth={2.5}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
        </svg>
      )}
    </button>
  )
}

export function ConnectCalendarModal({ onClose }: Props) {
  const [loadingProvider, setLoadingProvider] = useState<Provider | null>(null)

  const googleMutation = useMutation({
    mutationFn: () => calendarApi.getGoogleAuthUrl(),
    onSuccess: (res) => {
      const data = res.data as CalendarAuthUrlResponse
      window.location.href = data.auth_url
    },
    onError: () => setLoadingProvider(null),
  })

  const microsoftMutation = useMutation({
    mutationFn: () => calendarApi.getMicrosoftAuthUrl(),
    onSuccess: (res) => {
      const data = res.data as CalendarAuthUrlResponse
      window.location.href = data.auth_url
    },
    onError: () => setLoadingProvider(null),
  })

  const handleConnect = (provider: Provider) => {
    setLoadingProvider(provider)
    if (provider === 'google') googleMutation.mutate()
    else microsoftMutation.mutate()
  }

  const anyError = googleMutation.isError || microsoftMutation.isError

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div style={{
        width: '100%', maxWidth: 460,
        background: '#fff', borderRadius: 20,
        boxShadow: '0 20px 60px rgba(0,0,0,.15)',
        overflow: 'hidden',
      }}>
        {/* Header */}
        <div style={{ padding: '24px 24px 0', display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
          <div>
            <h2 style={{ fontSize: 18, fontWeight: 800, color: '#0c1a2e' }}>
              Connect a Calendar
            </h2>
            <p style={{ fontSize: 13, color: '#64748b', marginTop: 4 }}>
              Sync meetings automatically and detect completed sessions.
            </p>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'none', border: 'none', cursor: 'pointer',
              padding: 4, borderRadius: 8, color: '#94a3b8',
              display: 'flex', alignItems: 'center',
            }}
          >
            <svg width={18} height={18} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Body */}
        <div style={{ padding: '20px 24px 24px', display: 'flex', flexDirection: 'column', gap: 10 }}>
          <ProviderButton
            provider="google"
            onConnect={handleConnect}
            loading={loadingProvider === 'google'}
          />
          <ProviderButton
            provider="microsoft"
            onConnect={handleConnect}
            loading={loadingProvider === 'microsoft'}
          />

          {anyError && (
            <p style={{ fontSize: 12, color: '#dc2626', textAlign: 'center', marginTop: 4 }}>
              Connection failed. Please try again.
            </p>
          )}

          <p style={{
            fontSize: 11, color: '#94a3b8', textAlign: 'center', marginTop: 8,
            lineHeight: 1.5,
          }}>
            Read-only access only. We never modify your calendar events.
          </p>
        </div>
      </div>
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  )
}
