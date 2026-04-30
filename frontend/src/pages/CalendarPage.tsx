import { useState, useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { format, isToday, isTomorrow, isYesterday } from 'date-fns'
import {
  Calendar, RefreshCw, Plus, Link2, Users, Clock,
  CheckCircle2, AlertCircle, Zap, Trash2, ExternalLink,
} from 'lucide-react'
import { calendarApi } from '@/lib/api'
import { ConnectCalendarModal } from '@/components/ConnectCalendarModal'
import type { CalendarEvent, CalendarEventListResponse, ConnectedAccount } from '@/types'

// ── Palette (matches app cyan theme) ─────────────────────────────────────────
const C = {
  50: '#ecfeff', 100: '#cffafe', 200: '#a5f3fc',
  400: '#22d3ee', 500: '#06b6d4', 600: '#0891b2', 700: '#0e7490',
}

const PLATFORM_META = {
  google: {
    label: 'Google',
    color: '#4285F4',
    bg: '#eff6ff',
    icon: (
      <svg viewBox="0 0 24 24" width={13} height={13}>
        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" />
        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
      </svg>
    ),
  },
  microsoft: {
    label: 'Microsoft',
    color: '#0078d4',
    bg: '#eff6ff',
    icon: (
      <svg viewBox="0 0 24 24" width={13} height={13}>
        <path fill="#F25022" d="M1 1h10.5v10.5H1z" />
        <path fill="#7FBA00" d="M12.5 1H23v10.5H12.5z" />
        <path fill="#00A4EF" d="M1 12.5h10.5V23H1z" />
        <path fill="#FFB900" d="M12.5 12.5H23V23H12.5z" />
      </svg>
    ),
  },
} as const

// ── Helper: human-friendly date label ────────────────────────────────────────
function friendlyDate(iso: string): string {
  const d = new Date(iso)
  if (isToday(d)) return `Today, ${format(d, 'h:mm a')}`
  if (isTomorrow(d)) return `Tomorrow, ${format(d, 'h:mm a')}`
  if (isYesterday(d)) return `Yesterday, ${format(d, 'h:mm a')}`
  return format(d, 'MMM d, h:mm a')
}

function durationLabel(start: string, end: string): string {
  const mins = Math.round((new Date(end).getTime() - new Date(start).getTime()) / 60000)
  if (mins < 60) return `${mins}m`
  const h = Math.floor(mins / 60), m = mins % 60
  return m ? `${h}h ${m}m` : `${h}h`
}

// ── Connected account badge ───────────────────────────────────────────────────
function AccountBadge({
  account,
  onDisconnect,
}: {
  account: ConnectedAccount
  onDisconnect: (id: string) => void
}) {
  const [hov, setHov] = useState(false)
  const meta = PLATFORM_META[account.provider]
  return (
    <div
      onMouseEnter={() => setHov(true)}
      onMouseLeave={() => setHov(false)}
      style={{
        display: 'flex', alignItems: 'center', gap: 8,
        padding: '8px 12px', borderRadius: 99,
        background: hov ? '#fef2f2' : '#f8fafc',
        border: `1px solid ${hov ? '#fecaca' : '#e2e8f0'}`,
        transition: 'all .15s',
      }}
    >
      {meta.icon}
      <span style={{ fontSize: 12, fontWeight: 600, color: '#0c1a2e' }}>
        {account.provider_email ?? meta.label}
      </span>
      <button
        onClick={() => onDisconnect(account.account_id)}
        title="Disconnect"
        style={{
          background: 'none', border: 'none', padding: 0, cursor: 'pointer',
          display: 'flex', alignItems: 'center', color: '#94a3b8',
          marginLeft: 2,
        }}
      >
        <Trash2 size={12} color={hov ? '#dc2626' : '#94a3b8'} />
      </button>
    </div>
  )
}

// ── Event card ────────────────────────────────────────────────────────────────
function EventCard({
  event,
  onProcess,
  processing,
}: {
  event: CalendarEvent
  onProcess: (id: string) => void
  processing: boolean
}) {
  const navigate = useNavigate()
  const [hov, setHov] = useState(false)
  const meta = PLATFORM_META[event.platform]
  const isCompleted = event.is_completed
  const isProcessed = event.processed

  return (
    <div
      onMouseEnter={() => setHov(true)}
      onMouseLeave={() => setHov(false)}
      style={{
        background: '#fff',
        border: `1px solid ${hov ? C[200] : '#e0f2fe'}`,
        borderRadius: 16,
        padding: '16px 18px',
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        transition: 'all .18s',
        transform: hov ? 'translateY(-1px)' : 'none',
        boxShadow: hov ? '0 4px 16px rgba(6,182,212,.08)' : '0 1px 3px rgba(0,0,0,.03)',
        opacity: event.status === 'cancelled' ? 0.5 : 1,
      }}
    >
      {/* Top row: platform badge + status */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <div style={{
            display: 'flex', alignItems: 'center', gap: 4,
            padding: '3px 8px', borderRadius: 99,
            background: meta.bg, border: `1px solid ${meta.color}22`,
          }}>
            {meta.icon}
            <span style={{ fontSize: 10, fontWeight: 600, color: meta.color }}>
              {meta.label}
            </span>
          </div>
          {event.meeting_link && (
            <a
              href={event.meeting_link}
              target="_blank"
              rel="noopener noreferrer"
              title="Join meeting"
              style={{ display: 'flex', alignItems: 'center' }}
            >
              <div style={{
                display: 'flex', alignItems: 'center', gap: 3,
                padding: '3px 7px', borderRadius: 99,
                background: '#f0fdf4', border: '1px solid #bbf7d0',
              }}>
                <Link2 size={9} color="#16a34a" />
                <span style={{ fontSize: 10, fontWeight: 600, color: '#16a34a' }}>Link</span>
              </div>
            </a>
          )}
        </div>
        {/* Status chip */}
        {isCompleted && isProcessed ? (
          <div style={{
            display: 'flex', alignItems: 'center', gap: 4,
            padding: '3px 9px', borderRadius: 99,
            background: C[50], border: `1px solid ${C[200]}`,
          }}>
            <CheckCircle2 size={10} color={C[600]} />
            <span style={{ fontSize: 10, fontWeight: 600, color: C[700] }}>Processed</span>
          </div>
        ) : isCompleted ? (
          <div style={{
            display: 'flex', alignItems: 'center', gap: 4,
            padding: '3px 9px', borderRadius: 99,
            background: '#fef3c7', border: '1px solid #fde68a',
          }}>
            <AlertCircle size={10} color="#d97706" />
            <span style={{ fontSize: 10, fontWeight: 600, color: '#92400e' }}>Completed</span>
          </div>
        ) : (
          <div style={{
            display: 'flex', alignItems: 'center', gap: 4,
            padding: '3px 9px', borderRadius: 99,
            background: '#f0fdf4', border: '1px solid #bbf7d0',
          }}>
            <div style={{ width: 6, height: 6, borderRadius: '50%', background: '#22c55e' }} />
            <span style={{ fontSize: 10, fontWeight: 600, color: '#15803d' }}>Upcoming</span>
          </div>
        )}
      </div>

      {/* Title */}
      <p style={{
        fontSize: 14, fontWeight: 700, color: '#0c1a2e',
        whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
      }}>
        {event.title ?? '(No title)'}
      </p>

      {/* Time row */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
          <Clock size={11} color="#94a3b8" />
          <span style={{ fontSize: 12, color: '#64748b' }}>{friendlyDate(event.start_time)}</span>
        </div>
        <span style={{ fontSize: 11, color: '#94a3b8', fontWeight: 500 }}>
          {durationLabel(event.start_time, event.end_time)}
        </span>
        {event.participants.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <Users size={11} color="#94a3b8" />
            <span style={{ fontSize: 12, color: '#64748b' }}>
              {event.participants.length} attendee{event.participants.length !== 1 ? 's' : ''}
            </span>
          </div>
        )}
      </div>

      {/* Organizer */}
      {event.organizer_name && (
        <p style={{ fontSize: 11, color: '#94a3b8' }}>
          Organized by <span style={{ fontWeight: 600, color: '#64748b' }}>{event.organizer_name}</span>
        </p>
      )}

      {/* Action row */}
      {isCompleted && (
        <div style={{
          borderTop: '1px solid #f0f9ff', paddingTop: 10,
          display: 'flex', alignItems: 'center', gap: 8,
        }}>
          {isProcessed && event.linked_meeting_id ? (
            <button
              onClick={() => navigate(`/meetings/${event.linked_meeting_id}`)}
              style={{
                flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                padding: '8px 14px', borderRadius: 10, fontSize: 12, fontWeight: 700,
                background: C[50], border: `1px solid ${C[200]}`, color: C[700],
                cursor: 'pointer', transition: 'all .15s',
              }}
            >
              <ExternalLink size={12} /> View Meeting
            </button>
          ) : (
            <button
              onClick={() => onProcess(event.event_id)}
              disabled={processing}
              style={{
                flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                padding: '8px 14px', borderRadius: 10, fontSize: 12, fontWeight: 700,
                background: `linear-gradient(135deg,${C[500]},${C[700]})`,
                border: 'none', color: '#fff', cursor: processing ? 'not-allowed' : 'pointer',
                opacity: processing ? 0.7 : 1,
                boxShadow: `0 3px 10px ${C[500]}40`,
              }}
            >
              {processing ? (
                <div style={{
                  width: 12, height: 12, borderRadius: '50%',
                  border: '2px solid #fff4', borderTopColor: '#fff',
                  animation: 'spin .7s linear infinite',
                }} />
              ) : <Zap size={12} />}
              {processing ? 'Creating...' : 'Process Meeting'}
            </button>
          )}
        </div>
      )}
    </div>
  )
}

// ── Empty state ───────────────────────────────────────────────────────────────
function EmptyState({ filter, onConnect }: { filter: string | null; onConnect: () => void }) {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center',
      justifyContent: 'center', padding: '60px 32px', textAlign: 'center',
    }}>
      <div style={{
        width: 64, height: 64, borderRadius: 20,
        background: C[50], border: `1.5px solid ${C[200]}`,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        marginBottom: 16,
      }}>
        <Calendar size={28} color={C[500]} />
      </div>
      <p style={{ fontSize: 16, fontWeight: 700, color: '#0c1a2e', marginBottom: 6 }}>
        {filter === 'upcoming'
          ? 'No upcoming meetings'
          : filter === 'past'
          ? 'No past meetings found'
          : 'No calendar events yet'}
      </p>
      <p style={{ fontSize: 13, color: '#64748b', maxWidth: 300, lineHeight: 1.5, marginBottom: 20 }}>
        {filter
          ? 'Try syncing your calendars or switching the filter.'
          : 'Connect Google or Microsoft Calendar to automatically sync your meetings.'}
      </p>
      {!filter && (
        <button
          onClick={onConnect}
          style={{
            display: 'flex', alignItems: 'center', gap: 8,
            padding: '10px 20px', borderRadius: 12, fontSize: 13, fontWeight: 700,
            background: `linear-gradient(135deg,${C[500]},${C[700]})`,
            color: '#fff', border: 'none', cursor: 'pointer',
            boxShadow: `0 4px 16px ${C[500]}40`,
          }}
        >
          <Plus size={15} /> Connect Calendar
        </button>
      )}
    </div>
  )
}

// ── Main page ────────────────────────────────────────────────────────────────
type FilterTab = 'all' | 'upcoming' | 'past'

export function CalendarPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const queryClient = useQueryClient()
  const [showConnect, setShowConnect] = useState(false)
  const [activeTab, setActiveTab] = useState<FilterTab>('upcoming')
  const [processingId, setProcessingId] = useState<string | null>(null)

  // Show toast on OAuth return
  const connected = searchParams.get('connected')
  const oauthError = searchParams.get('error')

  useEffect(() => {
    if (connected) {
      queryClient.invalidateQueries({ queryKey: ['calendar'] })
      // Clean URL without reload
      window.history.replaceState({}, '', '/calendar')
    }
  }, [connected, queryClient])

  // Data queries
  const accountsQuery = useQuery({
    queryKey: ['calendar', 'accounts'],
    queryFn: () => calendarApi.listAccounts(),
    select: (res) => res.data as ConnectedAccount[],
  })

  const eventsQuery = useQuery({
    queryKey: ['calendar', 'events', activeTab],
    queryFn: () => calendarApi.listEvents(1, 100, activeTab === 'all' ? undefined : activeTab),
    select: (res) => res.data as CalendarEventListResponse,
    enabled: (accountsQuery.data?.length ?? 0) > 0,
  })

  // Mutations
  const syncMutation = useMutation({
    mutationFn: () => calendarApi.sync(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['calendar'] }),
  })

  const disconnectMutation = useMutation({
    mutationFn: (accountId: string) => calendarApi.disconnectAccount(accountId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['calendar'] }),
  })

  const processMutation = useMutation({
    mutationFn: (eventId: string) => calendarApi.processEvent(eventId),
    onSuccess: (res, _eventId) => {
      queryClient.invalidateQueries({ queryKey: ['calendar'] })
      setProcessingId(null)
      const meetingId = res.data?.meeting_id
      if (meetingId) navigate(`/meetings/${meetingId}`)
    },
    onError: () => setProcessingId(null),
  })

  const accounts = accountsQuery.data ?? []
  const eventsData = eventsQuery.data
  const events = eventsData?.items ?? []

  const tabs: { id: FilterTab; label: string; count?: number }[] = [
    { id: 'upcoming', label: 'Upcoming', count: eventsData?.upcoming_count },
    { id: 'past',     label: 'Past',     count: eventsData?.past_count },
    { id: 'all',      label: 'All' },
  ]

  return (
    <div style={{ padding: '28px 32px', minHeight: '100%' }}>

      {/* OAuth return banner */}
      {connected && (
        <div style={{
          marginBottom: 20, padding: '12px 16px', borderRadius: 12,
          background: '#f0fdf4', border: '1px solid #bbf7d0',
          display: 'flex', alignItems: 'center', gap: 10,
        }}>
          <CheckCircle2 size={16} color="#16a34a" />
          <span style={{ fontSize: 13, fontWeight: 600, color: '#15803d' }}>
            {connected === 'google' ? 'Google' : 'Microsoft'} Calendar connected! Syncing your events now.
          </span>
        </div>
      )}
      {oauthError && (
        <div style={{
          marginBottom: 20, padding: '12px 16px', borderRadius: 12,
          background: '#fef2f2', border: '1px solid #fecaca',
          display: 'flex', alignItems: 'center', gap: 10,
        }}>
          <AlertCircle size={16} color="#dc2626" />
          <span style={{ fontSize: 13, fontWeight: 600, color: '#dc2626' }}>
            Calendar connection failed. Please try again.
          </span>
        </div>
      )}

      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 24, flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 800, color: '#0c1a2e', letterSpacing: '-.02em' }}>
            Calendar
          </h1>
          <p style={{ fontSize: 13, color: '#64748b', marginTop: 3 }}>
            {accounts.length === 0
              ? 'Connect a calendar to sync your meetings.'
              : `${eventsData?.total ?? 0} events · ${eventsData?.upcoming_count ?? 0} upcoming`}
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          {/* Connected account badges */}
          {accounts.map(account => (
            <AccountBadge
              key={account.account_id}
              account={account}
              onDisconnect={(id) => disconnectMutation.mutate(id)}
            />
          ))}

          {/* Sync button */}
          {accounts.length > 0 && (
            <button
              onClick={() => syncMutation.mutate()}
              disabled={syncMutation.isPending}
              title="Sync now"
              style={{
                display: 'flex', alignItems: 'center', gap: 6,
                padding: '8px 14px', borderRadius: 10,
                background: '#fff', border: '1px solid #e2e8f0',
                fontSize: 12, fontWeight: 600, color: '#64748b',
                cursor: syncMutation.isPending ? 'not-allowed' : 'pointer',
                transition: 'all .15s',
              }}
            >
              <RefreshCw
                size={13}
                style={{ animation: syncMutation.isPending ? 'spin .7s linear infinite' : 'none' }}
              />
              {syncMutation.isPending ? 'Syncing...' : 'Sync'}
            </button>
          )}

          {/* Connect button */}
          <button
            onClick={() => setShowConnect(true)}
            style={{
              display: 'flex', alignItems: 'center', gap: 7,
              padding: '9px 16px', borderRadius: 11,
              background: `linear-gradient(135deg,${C[500]},${C[700]})`,
              color: '#fff', border: 'none', fontSize: 12, fontWeight: 700,
              cursor: 'pointer', boxShadow: `0 3px 12px ${C[500]}40`,
            }}
          >
            <Plus size={14} /> Connect Calendar
          </button>
        </div>
      </div>

      {/* Filter tabs */}
      {accounts.length > 0 && (
        <div style={{
          display: 'flex', gap: 4, marginBottom: 20,
          background: '#f8fafc', padding: 4, borderRadius: 12,
          width: 'fit-content', border: '1px solid #e2e8f0',
        }}>
          {tabs.map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              style={{
                padding: '7px 16px', borderRadius: 9, fontSize: 13, fontWeight: 600,
                background: activeTab === tab.id ? '#fff' : 'transparent',
                border: activeTab === tab.id ? '1px solid #e2e8f0' : '1px solid transparent',
                color: activeTab === tab.id ? C[700] : '#64748b',
                cursor: 'pointer', transition: 'all .15s',
                boxShadow: activeTab === tab.id ? '0 1px 3px rgba(0,0,0,.06)' : 'none',
                display: 'flex', alignItems: 'center', gap: 6,
              }}
            >
              {tab.label}
              {tab.count !== undefined && (
                <span style={{
                  fontSize: 10, fontWeight: 700, minWidth: 18,
                  padding: '1px 5px', borderRadius: 99,
                  background: activeTab === tab.id ? C[50] : '#e2e8f0',
                  color: activeTab === tab.id ? C[600] : '#94a3b8',
                }}>
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>
      )}

      {/* Events grid */}
      {eventsQuery.isLoading ? (
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))',
          gap: 14,
        }}>
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="skeleton"
              style={{ height: 170, borderRadius: 16 }}
            />
          ))}
        </div>
      ) : events.length === 0 ? (
        <EmptyState
          filter={activeTab === 'all' ? null : activeTab}
          onConnect={() => setShowConnect(true)}
        />
      ) : (
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))',
          gap: 14,
        }}>
          {events.map(event => (
            <EventCard
              key={event.event_id}
              event={event}
              processing={processingId === event.event_id}
              onProcess={(id) => {
                setProcessingId(id)
                processMutation.mutate(id)
              }}
            />
          ))}
        </div>
      )}

      {/* Connect modal */}
      {showConnect && <ConnectCalendarModal onClose={() => setShowConnect(false)} />}

      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  )
}
