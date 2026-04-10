import { clsx } from 'clsx'
import type { MeetingStatus } from '@/types'

interface Step {
  id: MeetingStatus | 'upload'
  label: string
  description: string
}

const STEPS: Step[] = [
  { id: 'upload',                label: 'Recording',     description: 'Audio file uploaded'              },
  { id: 'processing',            label: 'Transcription', description: 'Speech-to-text with diarization'  },
  { id: 'needs_speaker_mapping', label: 'Speaker ID',    description: 'Map speakers to attendees'        },
  { id: 'needs_review',          label: 'AI Extraction', description: 'Tasks extracted from transcript'  },
  { id: 'active',                label: 'Emails Sent',   description: 'Assignees notified via email'     },
]

const ORDER: Step['id'][] = [
  'upload', 'processing', 'needs_speaker_mapping', 'needs_review', 'active',
]

function getStepState(
  stepId: Step['id'],
  status: MeetingStatus,
): 'complete' | 'active' | 'upcoming' | 'error' {
  if (status === 'processing_failed' || status === 'cancelled') {
    return stepId === 'processing' ? 'error' : 'upcoming'
  }
  const currentIdx = ORDER.indexOf(status === 'completed' ? 'active' : status as Step['id'])
  const stepIdx = ORDER.indexOf(stepId)
  if (stepIdx < currentIdx) return 'complete'
  if (stepIdx === currentIdx) return 'active'
  return 'upcoming'
}

interface Props {
  status: MeetingStatus
  progressPercentage: number
}

export function MeetingStatusStepper({ status, progressPercentage }: Props) {
  const isFailed    = status === 'processing_failed'
  const isCancelled = status === 'cancelled'
  const isCompleted = status === 'completed'

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
      {/* Header */}
      <div className="mb-5 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-900">Processing Pipeline</h2>
        <span className={clsx(
          'text-xs font-medium',
          isFailed    && 'text-red-500',
          isCancelled && 'text-slate-400 italic',
          !isFailed && !isCancelled && 'text-slate-500',
        )}>
          {isFailed    ? 'Failed'
           : isCancelled ? 'Cancelled'
           : isCompleted ? '100%'
           : `${progressPercentage}%`}
        </span>
      </div>

      {/* Progress bar */}
      <div className="mb-6 h-1 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className={clsx(
            'h-full rounded-full transition-all duration-700',
            (isFailed || isCancelled) ? 'bg-red-400' : 'bg-brand-500',
          )}
          style={{ width: `${isCompleted ? 100 : progressPercentage}%` }}
        />
      </div>

      {/* Steps */}
      <ol className="space-y-0">
        {STEPS.map((step, i) => {
          const state = getStepState(step.id, status)
          const isLast = i === STEPS.length - 1
          return (
            <li key={step.id} className="flex gap-4">
              {/* Icon + connector */}
              <div className="flex flex-col items-center">
                <div className={clsx(
                  'flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 transition-all',
                  state === 'complete' && 'border-brand-500 bg-brand-500',
                  state === 'active'   && 'border-brand-500 bg-white',
                  state === 'upcoming' && 'border-slate-200 bg-white',
                  state === 'error'    && 'border-red-500 bg-red-500',
                )}>
                  {state === 'complete' && <CheckIcon className="h-3.5 w-3.5 text-white" />}
                  {state === 'active' && (
                    status === 'processing'
                      ? <div className="h-3 w-3 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" />
                      : <div className="h-2 w-2 rounded-full bg-brand-500" />
                  )}
                  {state === 'upcoming' && <div className="h-2 w-2 rounded-full bg-slate-200" />}
                  {state === 'error'    && <XIcon className="h-3.5 w-3.5 text-white" />}
                </div>
                {!isLast && (
                  <div className={clsx(
                    'mt-1 w-0.5 flex-1',
                    state === 'complete' ? 'bg-brand-200' : 'bg-slate-100',
                  )} style={{ minHeight: '20px' }} />
                )}
              </div>

              {/* Text */}
              <div className={clsx('pb-5', isLast && 'pb-0')}>
                <p className={clsx(
                  'text-sm font-medium leading-7',
                  state === 'complete' && 'text-slate-700',
                  state === 'active'   && 'text-slate-900',
                  state === 'upcoming' && 'text-slate-400',
                  state === 'error'    && 'text-red-600',
                )}>
                  {step.label}
                </p>
                <p className={clsx(
                  'text-xs',
                  state === 'upcoming' ? 'text-slate-300' : 'text-slate-400',
                )}>
                  {step.description}
                </p>
              </div>
            </li>
          )
        })}
      </ol>
    </div>
  )
}

function CheckIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 20 20" fill="currentColor">
      <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
    </svg>
  )
}

function XIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 20 20" fill="currentColor">
      <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
    </svg>
  )
}
