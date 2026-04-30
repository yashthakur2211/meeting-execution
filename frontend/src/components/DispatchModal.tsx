import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Mail, Users, FileText, BarChart2, Send } from 'lucide-react'

export interface DispatchOptions {
  send_tasks: boolean
  send_followups: boolean
  send_summary: boolean
  send_report: boolean
}

interface Props {
  isOpen: boolean
  onClose: () => void
  onDispatch: (options: DispatchOptions) => void
  isPending: boolean
}

const OPTIONS = [
  {
    key: 'send_tasks' as const,
    icon: Mail,
    label: 'Send Assigned Tasks',
    description: 'Personalized email per assignee with their regular action items, deadlines, and one-click update links.',
  },
  {
    key: 'send_followups' as const,
    icon: Users,
    label: 'Send Follow-ups',
    description: 'Personalized email per assignee for follow-up items, including trigger conditions and expected outcomes.',
  },
  {
    key: 'send_summary' as const,
    icon: FileText,
    label: 'Send Basic Summary',
    description: 'Short meeting summary sent to all attendees.',
  },
  {
    key: 'send_report' as const,
    icon: BarChart2,
    label: 'Send Full Meeting Report',
    description: 'Detailed report with all tasks, priorities, and the meeting summary sent to you (organizer).',
  },
]

export function DispatchModal({ isOpen, onClose, onDispatch, isPending }: Props) {
  const [options, setOptions] = useState<DispatchOptions>({
    send_tasks: true,
    send_followups: false,
    send_summary: false,
    send_report: false,
  })
  const [hovered, setHovered] = useState<string | null>(null)

  const noneSelected = !Object.values(options).some(Boolean)
  const toggle = (key: keyof DispatchOptions) =>
    setOptions((prev) => ({ ...prev, [key]: !prev[key] }))

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            key="backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              position: 'fixed', inset: 0, zIndex: 40,
              background: 'rgba(14,30,54,0.32)', backdropFilter: 'blur(6px)',
            }}
            onClick={onClose}
          />

          {/* Panel */}
          <motion.div
            key="panel"
            initial={{ opacity: 0, scale: 0.95, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 12 }}
            transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
            style={{
              position: 'fixed', inset: 0, zIndex: 50,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              padding: 16,
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{
              width: '100%', maxWidth: 440,
              borderRadius: 22,
              border: '1.5px solid rgba(6,182,212,0.2)',
              background: 'rgba(255,255,255,0.98)',
              boxShadow: '0 24px 64px rgba(6,182,212,0.12), 0 4px 16px rgba(0,0,0,0.08)',
              overflow: 'hidden',
            }}>

              {/* Header */}
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                padding: '18px 20px 16px',
                borderBottom: '1px solid rgba(6,182,212,0.12)',
                background: 'linear-gradient(135deg, rgba(236,254,255,0.8), rgba(240,249,255,0.8))',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <div style={{
                    width: 34, height: 34, borderRadius: 10, flexShrink: 0,
                    background: 'linear-gradient(135deg,#06b6d4,#0284c7)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    boxShadow: '0 2px 8px rgba(6,182,212,0.35)',
                  }}>
                    <Send size={15} color="#fff" />
                  </div>
                  <div>
                    <p style={{ fontSize: 14, fontWeight: 800, color: '#0c4a6e', margin: 0 }}>Send Emails</p>
                    <p style={{ fontSize: 11, color: '#0891b2', margin: 0 }}>Select what to send</p>
                  </div>
                </div>
                <button
                  onClick={onClose}
                  style={{
                    background: 'rgba(6,182,212,0.08)', border: '1px solid rgba(6,182,212,0.15)',
                    borderRadius: 8, padding: 6, cursor: 'pointer',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    color: '#0891b2',
                  }}
                  onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = 'rgba(6,182,212,0.15)' }}
                  onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'rgba(6,182,212,0.08)' }}
                >
                  <X size={14} />
                </button>
              </div>

              {/* Option Cards */}
              <div style={{ padding: '14px 16px', display: 'flex', flexDirection: 'column', gap: 8 }}>
                {OPTIONS.map(({ key, icon: Icon, label, description }, idx) => {
                  const checked = options[key]
                  const isHovered = hovered === key
                  return (
                    <motion.button
                      key={key}
                      layout
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: idx * 0.06, duration: 0.2 }}
                      onClick={() => toggle(key)}
                      onMouseEnter={() => setHovered(key)}
                      onMouseLeave={() => setHovered(null)}
                      style={{
                        width: '100%', textAlign: 'left', cursor: 'pointer',
                        padding: '12px 14px',
                        borderRadius: 14,
                        border: checked
                          ? '1.5px solid rgba(6,182,212,0.4)'
                          : '1.5px solid rgba(226,232,240,0.8)',
                        background: checked
                          ? 'linear-gradient(135deg, rgba(236,254,255,0.9), rgba(224,242,254,0.7))'
                          : isHovered
                            ? 'rgba(248,250,252,0.9)'
                            : 'rgba(255,255,255,0.8)',
                        boxShadow: checked
                          ? '0 2px 12px rgba(6,182,212,0.10), inset 0 0 0 1px rgba(6,182,212,0.08)'
                          : isHovered
                            ? '0 2px 8px rgba(0,0,0,0.04)'
                            : 'none',
                        display: 'flex', alignItems: 'flex-start', gap: 12,
                        transition: 'all 0.18s ease',
                        position: 'relative', overflow: 'hidden',
                      }}
                    >
                      {/* Subtle glow when checked */}
                      {checked && (
                        <div style={{
                          position: 'absolute', top: 0, right: 0,
                          width: '50%', height: '100%',
                          background: 'radial-gradient(ellipse at right center, rgba(6,182,212,0.06), transparent)',
                          pointerEvents: 'none',
                        }} />
                      )}

                      {/* Checkbox */}
                      <div style={{
                        width: 18, height: 18, borderRadius: 5, flexShrink: 0,
                        marginTop: 2,
                        border: checked ? '2px solid #0891b2' : '2px solid #cbd5e1',
                        background: checked
                          ? 'linear-gradient(135deg,#06b6d4,#0284c7)'
                          : 'white',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        transition: 'all 0.15s ease',
                        boxShadow: checked ? '0 1px 6px rgba(6,182,212,0.3)' : 'none',
                      }}>
                        <AnimatePresence>
                          {checked && (
                            <motion.svg
                              initial={{ scale: 0, opacity: 0 }}
                              animate={{ scale: 1, opacity: 1 }}
                              exit={{ scale: 0, opacity: 0 }}
                              transition={{ type: 'spring', stiffness: 500, damping: 28 }}
                              viewBox="0 0 10 8" style={{ width: 10, height: 8 }}
                              fill="none" stroke="white" strokeWidth="2"
                            >
                              <polyline points="1,4 4,7 9,1" strokeLinecap="round" strokeLinejoin="round" />
                            </motion.svg>
                          )}
                        </AnimatePresence>
                      </div>

                      {/* Icon + Text */}
                      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, flex: 1 }}>
                        <div style={{
                          width: 30, height: 30, borderRadius: 8, flexShrink: 0,
                          background: checked
                            ? 'linear-gradient(135deg, rgba(6,182,212,0.15), rgba(2,132,199,0.12))'
                            : 'rgba(241,245,249,0.8)',
                          display: 'flex', alignItems: 'center', justifyContent: 'center',
                          transition: 'background 0.15s',
                        }}>
                          <Icon size={14} color={checked ? '#0891b2' : '#94a3b8'} />
                        </div>
                        <div>
                          <p style={{
                            fontSize: 13, fontWeight: 700,
                            color: checked ? '#0c4a6e' : '#374151',
                            margin: 0, transition: 'color 0.15s',
                          }}>
                            {label}
                          </p>
                          <p style={{
                            fontSize: 11, color: checked ? '#0369a1' : '#6b7280',
                            marginTop: 2, lineHeight: 1.45,
                          }}>
                            {description}
                          </p>
                        </div>
                      </div>
                    </motion.button>
                  )
                })}
              </div>

              {/* Footer */}
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 8,
                padding: '12px 16px 16px',
                borderTop: '1px solid rgba(6,182,212,0.1)',
              }}>
                <button
                  onClick={onClose}
                  style={{
                    padding: '8px 18px', borderRadius: 10, fontSize: 13, fontWeight: 600,
                    border: '1.5px solid rgba(6,182,212,0.2)',
                    background: 'white', color: '#64748b', cursor: 'pointer',
                    transition: 'all 0.15s',
                  }}
                  onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = '#f8fafc' }}
                  onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'white' }}
                >
                  Cancel
                </button>
                <motion.button
                  onClick={() => onDispatch(options)}
                  disabled={noneSelected || isPending}
                  whileHover={!noneSelected && !isPending ? { scale: 1.02 } : {}}
                  whileTap={!noneSelected && !isPending ? { scale: 0.97 } : {}}
                  style={{
                    display: 'flex', alignItems: 'center', gap: 7,
                    padding: '8px 20px', borderRadius: 10, fontSize: 13, fontWeight: 700,
                    border: 'none',
                    background: noneSelected || isPending
                      ? '#cbd5e1'
                      : 'linear-gradient(135deg,#06b6d4,#0284c7)',
                    color: 'white', cursor: noneSelected || isPending ? 'not-allowed' : 'pointer',
                    boxShadow: noneSelected || isPending ? 'none' : '0 2px 12px rgba(6,182,212,0.35)',
                    transition: 'background 0.2s, box-shadow 0.2s',
                  }}
                >
                  <Send size={13} />
                  {isPending ? 'Sending…' : 'Send'}
                </motion.button>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  )
}
