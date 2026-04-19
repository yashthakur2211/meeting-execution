import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Mail, Users, FileText, BarChart2, Send } from 'lucide-react'
import { clsx } from 'clsx'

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
            className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm"
            onClick={onClose}
          />

          {/* Panel */}
          <motion.div
            key="panel"
            initial={{ opacity: 0, scale: 0.96, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 8 }}
            transition={{ duration: 0.18 }}
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-xl">
              {/* Header */}
              <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50">
                    <Send size={15} className="text-brand-600" />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">Send Emails</h2>
                    <p className="text-xs text-slate-500">Select what to send</p>
                  </div>
                </div>
                <button
                  onClick={onClose}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors"
                >
                  <X size={15} />
                </button>
              </div>

              {/* Options */}
              <div className="space-y-2 p-4">
                {OPTIONS.map(({ key, icon: Icon, label, description }) => {
                  const checked = options[key]
                  return (
                    <button
                      key={key}
                      onClick={() => toggle(key)}
                      className={clsx(
                        'flex w-full items-start gap-3 rounded-xl border p-3.5 text-left transition-all duration-150',
                        checked
                          ? 'border-brand-200 bg-brand-50'
                          : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50',
                      )}
                    >
                      {/* Checkbox */}
                      <div
                        className={clsx(
                          'mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border-2 transition-colors',
                          checked
                            ? 'border-brand-600 bg-brand-600'
                            : 'border-slate-300 bg-white',
                        )}
                      >
                        {checked && (
                          <svg viewBox="0 0 10 8" className="h-2.5 w-2.5 fill-none stroke-white stroke-2">
                            <polyline points="1,4 4,7 9,1" strokeLinecap="round" strokeLinejoin="round" />
                          </svg>
                        )}
                      </div>

                      {/* Icon + text */}
                      <div className="flex items-start gap-2.5">
                        <Icon
                          size={15}
                          className={clsx(
                            'mt-0.5 shrink-0 transition-colors',
                            checked ? 'text-brand-600' : 'text-slate-400',
                          )}
                        />
                        <div>
                          <p className={clsx('text-sm font-medium', checked ? 'text-slate-900' : 'text-slate-700')}>
                            {label}
                          </p>
                          <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{description}</p>
                        </div>
                      </div>
                    </button>
                  )
                })}
              </div>

              {/* Footer */}
              <div className="flex items-center justify-end gap-2 border-t border-slate-100 px-4 py-3">
                <button
                  onClick={onClose}
                  className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  onClick={() => onDispatch(options)}
                  disabled={noneSelected || isPending}
                  className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 active:scale-95 disabled:opacity-50 transition-all"
                >
                  <Send size={13} />
                  {isPending ? 'Sending…' : 'Send'}
                </button>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  )
}
