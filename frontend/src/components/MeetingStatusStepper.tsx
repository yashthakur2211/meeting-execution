import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import type { Attendee, MeetingStatus } from '@/types'

type StepState = 'done' | 'active' | 'paused' | 'error' | 'pending'

const AVATAR_COLORS = ['#2563EB', '#8B5CF6', '#10B981', '#F59E0B', '#EF4444', '#06B6D4']

function getStepStates(status: MeetingStatus): StepState[] {
  switch (status) {
    case 'pending':               return ['active',  'pending', 'pending', 'pending', 'pending']
    case 'processing':            return ['done',    'active',  'pending', 'pending', 'pending']
    case 'needs_speaker_mapping': return ['done',    'done',    'paused',  'pending', 'pending']
    case 'needs_review':
    case 'needs_confirmation':    return ['done',    'done',    'done',    'done',    'paused' ]
    case 'active':
    case 'completed':             return ['done',    'done',    'done',    'done',    'done'   ]
    case 'processing_failed':     return ['done',    'error',   'pending', 'pending', 'pending']
    case 'cancelled':             return ['done',    'pending', 'pending', 'pending', 'pending']
    default:                      return ['pending', 'pending', 'pending', 'pending', 'pending']
  }
}

function stepTimeLabel(state: StepState): string {
  if (state === 'done') return 'Completed'
  if (state === 'active') return 'In progress…'
  if (state === 'paused') return 'Action required'
  if (state === 'error') return 'Failed'
  return ''
}

function StepIcon({ state }: { state: StepState }) {
  if (state === 'done') {
    return (
      <svg width="17" height="17" viewBox="0 0 17 17" fill="none">
        <polyline points="3,8.5 7,12 14,5" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }
  if (state === 'error') {
    return (
      <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
        <path d="M3 3l9 9M12 3l-9 9" stroke="white" strokeWidth="2.2" strokeLinecap="round" />
      </svg>
    )
  }
  return null
}

interface Props {
  status: MeetingStatus
  progressPercentage: number
  attendees?: Attendee[]
  onReviewTasks?: () => void
  onSendEmails?: () => void
  onMapSpeakers?: () => void
}

const STEP_LABELS = ['Recording', 'Transcription', 'Speaker ID', 'AI Extraction', 'Emails Sent']
const STEP_DESCS  = [
  'Audio file uploaded',
  'Speech-to-text with diarization',
  'Map speakers to attendees',
  'Tasks extracted from transcript',
  'Assignees notified via email',
]
const STEP_ICONS = [
  // Recording
  <svg key="rec" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="9"/></svg>,
  // Transcription
  <svg key="trans" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>,
  // Speaker ID
  <svg key="spk" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>,
  // AI Extraction
  <svg key="ai" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>,
  // Emails
  <svg key="mail" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>,
]

export function MeetingStatusStepper({ status, progressPercentage, attendees = [], onReviewTasks, onSendEmails, onMapSpeakers }: Props) {
  const isFailed    = status === 'processing_failed'
  const isCancelled = status === 'cancelled'
  const isCompleted = status === 'completed'
  const pct         = isCompleted ? 100 : progressPercentage

  const stepStates = getStepStates(status)
  const [animPct, setAnimPct] = useState(0)
  useEffect(() => { const t = setTimeout(() => setAnimPct(pct), 150); return () => clearTimeout(t) }, [pct])

  const statusBadge = isFailed
    ? { label: 'Failed',          bg: '#FEE2E2', color: '#991B1B', dot: '#EF4444' }
    : isCancelled
    ? { label: 'Cancelled',       bg: '#F1F5F9', color: '#475569', dot: '#94A3B8' }
    : isCompleted
    ? { label: 'Completed',       bg: '#DCFCE7', color: '#15803D', dot: '#16A34A' }
    : (status === 'needs_review' || status === 'needs_confirmation')
    ? { label: 'Awaiting Review', bg: '#FEF3C7', color: '#92400E', dot: '#D97706' }
    : { label: 'Processing',      bg: '#DBEAFE', color: '#1D4ED8', dot: '#2563EB' }


  return (
    <div style={{
      background: 'white',
      borderRadius: 16,
      border: '1px solid #E2E8F0',
      overflow: 'hidden',
      boxShadow: '0 1px 4px rgba(0,0,0,0.04)',
    }}>
      {/* Header */}
      <div style={{ padding: '20px 24px 0', display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <svg width="16" height="16" fill="none" stroke="#2563EB" strokeWidth="2" viewBox="0 0 24 24">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
          </svg>
          <span style={{ fontWeight: 700, fontSize: 15, color: '#1E293B' }}>Processing Pipeline</span>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ fontWeight: 700, fontSize: 22, color: isFailed ? '#EF4444' : '#2563EB', lineHeight: 1 }}>
            {isFailed ? '—' : isCancelled ? '—' : `${animPct}%`}
            <span style={{ fontSize: 12, fontWeight: 400, color: '#64748B', marginLeft: 2 }}>complete</span>
          </div>
          <div style={{
            marginTop: 6, display: 'inline-flex', alignItems: 'center', gap: 5,
            background: statusBadge.bg, color: statusBadge.color,
            fontSize: 10.5, fontWeight: 600, padding: '3px 8px', borderRadius: 99,
          }}>
            <span style={{
              width: 6, height: 6, borderRadius: '50%', background: statusBadge.dot, flexShrink: 0,
              ...(status === 'processing' ? { animation: 'livePulse 1.5s ease-in-out infinite' } : {}),
            }} />
            {statusBadge.label}
          </div>
        </div>
      </div>

      {/* Progress bar */}
      <div style={{ margin: '16px 24px 0', height: 8, background: '#DBEAFE', borderRadius: 99, overflow: 'hidden', position: 'relative' }}>
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${animPct}%` }}
          transition={{ duration: 0.9, ease: 'easeOut' }}
          style={{
            height: '100%', borderRadius: 99,
            background: (isFailed || isCancelled) ? '#EF4444' : 'linear-gradient(90deg, #2563EB, #60A5FA)',
          }}
        />
      </div>

      {/* Step dots */}
      <div style={{ padding: '6px 24px 0', display: 'flex', justifyContent: 'space-between' }}>
        {stepStates.map((s, i) => (
          <div key={i} style={{
            width: 6, height: 6, borderRadius: '50%',
            background: s === 'done' ? '#2563EB' : s === 'paused' ? '#FCD34D' : s === 'error' ? '#EF4444' : '#E2E8F0',
            transition: 'background 0.3s',
          }} />
        ))}
      </div>

      {/* Steps */}
      <div style={{ padding: '20px 24px 24px' }}>
        {STEP_LABELS.map((label, i) => {
          const state  = stepStates[i]
          const isLast = i === STEP_LABELS.length - 1
          const isReviewStep   = isLast && (state === 'paused') && (status === 'needs_review' || status === 'needs_confirmation')
          const isSpeakerStep  = i === 2 && state === 'paused'
          const isActiveStep   = state === 'active'

          const iconBg = state === 'done'
            ? '#2563EB'
            : state === 'active'
            ? 'white'
            : state === 'paused'
            ? '#FFFBEB'
            : state === 'error'
            ? '#EF4444'
            : '#F1F5F9'

          const iconBorder = state === 'done' || state === 'error'
            ? 'none'
            : state === 'active'
            ? '2px solid #2563EB'
            : state === 'paused'
            ? '2px solid #FCD34D'
            : '2px solid #E2E8F0'

          const iconBoxShadow = state === 'done'
            ? '0 0 0 4px #DBEAFE'
            : state === 'active'
            ? '0 0 0 4px #DBEAFE'
            : state === 'paused'
            ? '0 0 0 4px #FEF3C7'
            : 'none'

          const iconColor = state === 'done' || state === 'error'
            ? 'white'
            : state === 'active'
            ? '#2563EB'
            : state === 'paused'
            ? '#D97706'
            : '#94A3B8'

          const connectorColor = state === 'done' ? '#2563EB' : '#E2E8F0'

          return (
            <div key={label} style={{ display: 'flex', alignItems: 'flex-start', gap: 16 }}>
              {/* Left: icon + connector */}
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', flexShrink: 0 }}>
                <div style={{
                  width: 36, height: 36, borderRadius: '50%', flexShrink: 0,
                  background: iconBg, border: iconBorder, boxShadow: iconBoxShadow,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  color: iconColor, transition: 'all 0.3s', position: 'relative', zIndex: 1,
                  ...(state === 'active' ? { animation: 'pulseRing 2s ease-in-out infinite' } : {}),
                }}>
                  {(state === 'done' || state === 'error') ? (
                    <StepIcon state={state} />
                  ) : state === 'active' && status === 'processing' && i === 1 ? (
                    <div style={{
                      width: 16, height: 16, borderRadius: '50%',
                      border: '2.5px solid #BFDBFE', borderTopColor: '#2563EB',
                      animation: 'spin 0.8s linear infinite',
                    }} />
                  ) : (
                    <span style={{ color: iconColor }}>{STEP_ICONS[i]}</span>
                  )}
                </div>
                {!isLast && (
                  <div style={{
                    width: 2, flex: 1, minHeight: 28, margin: '2px 0',
                    background: connectorColor, borderRadius: 1,
                  }} />
                )}
              </div>

              {/* Right: content */}
              <div style={{ flex: 1, paddingBottom: isLast ? 0 : 24, paddingTop: 6 }}>
                {/* Step name + chip */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <span style={{
                    fontWeight: 600, fontSize: 14, color:
                      state === 'done'    ? '#1E293B' :
                      state === 'active'  ? '#2563EB' :
                      state === 'paused'  ? '#92400E' :
                      state === 'error'   ? '#991B1B' :
                      '#94A3B8',
                  }}>
                    {label}
                  </span>
                  {state === 'done' && (
                    <span style={{ fontSize: 10.5, fontWeight: 600, padding: '2px 7px', borderRadius: 99, background: '#DCFCE7', color: '#15803D' }}>
                      Done
                    </span>
                  )}
                  {state === 'paused' && (
                    <span style={{ fontSize: 10.5, fontWeight: 600, padding: '2px 7px', borderRadius: 99, background: '#FEF3C7', color: '#92400E' }}>
                      {isReviewStep ? 'Review Required' : 'Awaiting Input'}
                    </span>
                  )}
                  {state === 'error' && (
                    <span style={{ fontSize: 10.5, fontWeight: 600, padding: '2px 7px', borderRadius: 99, background: '#FEE2E2', color: '#991B1B' }}>
                      Failed
                    </span>
                  )}
                </div>

                <div style={{ fontSize: 12.5, color: state === 'pending' ? '#CBD5E1' : '#64748B', marginTop: 2 }}>
                  {STEP_DESCS[i]}
                </div>
                <div style={{
                  fontSize: 11, marginTop: 3,
                  color: state === 'paused' ? '#D97706' : '#94A3B8',
                  fontWeight: state === 'paused' ? 600 : 400,
                }}>
                  {stepTimeLabel(state)}
                </div>

                {/* Active processing animation */}
                {isActiveStep && status === 'processing' && i === 1 && (
                  <div style={{
                    background: 'linear-gradient(135deg, #EFF6FF 0%, #F0FDF4 100%)',
                    border: '1px solid #BFDBFE', borderRadius: 12,
                    padding: '14px 16px', marginTop: 8,
                    display: 'flex', alignItems: 'center', gap: 14,
                  }}>
                    <div style={{ width: 44, height: 44, flexShrink: 0, position: 'relative' }}>
                      <div style={{
                        position: 'absolute', inset: 0,
                        border: '3px solid #BFDBFE', borderTopColor: '#2563EB',
                        borderRadius: '50%', animation: 'spin 1s linear infinite',
                      }} />
                      <div style={{
                        position: 'absolute', inset: 6, borderRadius: '50%',
                        background: '#2563EB', display: 'flex', alignItems: 'center', justifyContent: 'center',
                      }}>
                        <svg width="12" height="12" fill="none" stroke="white" strokeWidth="2.2" viewBox="0 0 24 24">
                          <path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
                        </svg>
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: '#2563EB' }}>Transcribing audio</div>
                      <div style={{ fontSize: 11.5, color: '#64748B', marginTop: 2 }}>Speech-to-text with speaker diarization</div>
                    </div>
                  </div>
                )}

                {/* Speaker mapping panel */}
                {isSpeakerStep && onMapSpeakers && (
                  <div style={{
                    background: 'linear-gradient(135deg, #FFFBEB 0%, #FFF7ED 100%)',
                    border: '1.5px solid #FDE68A', borderRadius: 14,
                    padding: '16px 18px', marginTop: 10,
                  }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, marginBottom: 12 }}>
                      <div style={{
                        width: 38, height: 38, flexShrink: 0, background: '#FEF3C7',
                        border: '1.5px solid #FDE68A', borderRadius: 10,
                        display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#D97706',
                      }}>
                        <svg width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                          <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>
                          <path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
                        </svg>
                      </div>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 13.5, color: '#92400E', marginBottom: 3 }}>Map Speakers</div>
                        <div style={{ fontSize: 12, color: '#B45309', lineHeight: 1.5 }}>
                          Speaker identities couldn't be resolved. Map each speaker so tasks are assigned correctly.
                        </div>
                      </div>
                    </div>
                    <button
                      onClick={onMapSpeakers}
                      style={{
                        width: '100%', background: '#2563EB', color: 'white',
                        border: 'none', borderRadius: 9, padding: '9px 14px',
                        fontSize: 13, fontWeight: 600, cursor: 'pointer',
                        display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                      }}
                    >
                      <svg width="14" height="14" fill="none" stroke="white" strokeWidth="2" viewBox="0 0 24 24">
                        <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>
                      </svg>
                      Map Speakers Now
                    </button>
                  </div>
                )}

                {/* Review & Send Emails panel */}
                {isReviewStep && (
                  <div style={{
                    background: 'linear-gradient(135deg, #FFFBEB 0%, #FFF7ED 100%)',
                    border: '1.5px solid #FDE68A', borderRadius: 14,
                    padding: '18px 20px', marginTop: 10,
                  }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 14, marginBottom: 14 }}>
                      <div style={{
                        width: 44, height: 44, flexShrink: 0, background: '#FEF3C7',
                        border: '1.5px solid #FDE68A', borderRadius: 12,
                        display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#D97706',
                      }}>
                        <svg width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                          <circle cx="12" cy="12" r="10"/>
                          <line x1="12" y1="8" x2="12" y2="12"/>
                          <line x1="12" y1="16" x2="12.01" y2="16"/>
                        </svg>
                      </div>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 14, color: '#92400E', marginBottom: 3 }}>Review &amp; Send Emails</div>
                        <div style={{ fontSize: 12, color: '#B45309', lineHeight: 1.5 }}>
                          Pipeline paused — tasks are ready. Review extracted tasks and confirm before notifying assignees.
                        </div>
                      </div>
                    </div>

                    {/* Assignee chips */}
                    {attendees.length > 0 && (
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}>
                        {attendees.slice(0, 4).map((a, idx) => (
                          <div key={a.attendance_id} style={{
                            display: 'flex', alignItems: 'center', gap: 5,
                            background: 'white', border: '1px solid #FDE68A',
                            borderRadius: 99, padding: '3px 10px 3px 5px',
                            fontSize: 11, fontWeight: 500, color: '#92400E',
                          }}>
                            <div style={{
                              width: 18, height: 18, borderRadius: '50%',
                              background: AVATAR_COLORS[idx % AVATAR_COLORS.length],
                              display: 'flex', alignItems: 'center', justifyContent: 'center',
                              fontSize: 8, fontWeight: 700, color: 'white', flexShrink: 0,
                            }}>
                              {(a.name ?? a.email)[0].toUpperCase()}
                            </div>
                            {a.name ?? a.email.split('@')[0]}
                          </div>
                        ))}
                        {attendees.length > 4 && (
                          <div style={{
                            background: 'white', border: '1px solid #FDE68A',
                            borderRadius: 99, padding: '3px 10px',
                            fontSize: 11, fontWeight: 500, color: '#92400E',
                          }}>
                            +{attendees.length - 4} more
                          </div>
                        )}
                      </div>
                    )}

                    <div style={{ display: 'flex', gap: 8 }}>
                      <button
                        onClick={onReviewTasks}
                        style={{
                          background: 'white', color: '#92400E',
                          border: '1.5px solid #FDE68A', borderRadius: 9,
                          padding: '9px 14px', fontSize: 13, fontWeight: 600, cursor: 'pointer',
                          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                          whiteSpace: 'nowrap',
                        }}
                      >
                        <svg width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                          <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
                        </svg>
                        Review Tasks
                      </button>
                      <button
                        onClick={onSendEmails}
                        style={{
                          flex: 1, background: '#2563EB', color: 'white',
                          border: 'none', borderRadius: 9, padding: '9px 14px',
                          fontSize: 13, fontWeight: 600, cursor: 'pointer',
                          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                        }}
                      >
                        <svg width="14" height="14" fill="none" stroke="white" strokeWidth="2" viewBox="0 0 24 24">
                          <line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>
                        </svg>
                        Send Emails Now
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )
        })}
      </div>

      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
        @keyframes pulseRing {
          0%, 100% { box-shadow: 0 0 0 4px #DBEAFE; }
          50% { box-shadow: 0 0 0 8px #BFDBFE; }
        }
        @keyframes livePulse {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.5; transform: scale(0.7); }
        }
      `}</style>
    </div>
  )
}
