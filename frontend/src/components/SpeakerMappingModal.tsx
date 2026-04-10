import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { meetingsApi, speakersApi } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import type { Attendee, UnmappedSpeaker } from '@/types'

interface Props {
  meetingId: string
  onClose:   () => void
  onSuccess: () => void
}

export function SpeakerMappingModal({ meetingId, onClose, onSuccess }: Props) {
  const [mappings, setMappings] = useState<Record<string, string>>({})

  const { data: unmappedData, isLoading: loadingUnmapped } = useQuery({
    queryKey: ['speakers', 'unmapped', meetingId],
    queryFn:  () => speakersApi.unmapped(meetingId).then((r) => r.data),
  })

  const { data: attendanceData, isLoading: loadingAttendees } = useQuery({
    queryKey: ['attendance', meetingId],
    queryFn:  () => meetingsApi.getAttendance(meetingId).then((r) => r.data),
  })

  const unmapped: UnmappedSpeaker[] = unmappedData?.unmapped ?? []
  const attendees: Attendee[]       = attendanceData?.items ?? []

  const submitMutation = useMutation({
    mutationFn: () => {
      const mappingList = Object.entries(mappings)
        .filter(([, email]) => email !== '')
        .map(([speaker_label, email]) => ({ speaker_label, email }))
      return speakersApi.submitMappings(meetingId, mappingList)
    },
    onSuccess,
  })

  const isLoading   = loadingUnmapped || loadingAttendees
  const allMapped   = unmapped.length > 0 && unmapped.every((s) => mappings[s.speaker_label])
  const submitCount = Object.values(mappings).filter(Boolean).length

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 backdrop-blur-sm sm:items-center p-4">
      <div className="w-full max-w-xl overflow-hidden rounded-xl bg-white shadow-modal animate-slide-up">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-100 px-6 py-5">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Map Speakers</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              Identify who each speaker is so tasks can be assigned correctly.
            </p>
          </div>
          <button
            onClick={onClose}
            className="ml-4 rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600"
          >
            <XIcon className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="max-h-[60vh] overflow-y-auto px-6 py-5">
          {isLoading ? (
            <div className="flex items-center justify-center py-10">
              <div className="h-6 w-6 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
            </div>
          ) : unmapped.length === 0 ? (
            <div className="py-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100">
                <CheckIcon className="h-6 w-6 text-emerald-600" />
              </div>
              <p className="text-sm font-medium text-slate-700">All speakers mapped</p>
              <p className="mt-0.5 text-xs text-slate-400">No unmapped speakers found.</p>
            </div>
          ) : (
            <div className="space-y-4">
              {unmapped.map((speaker) => {
                const isMapped = Boolean(mappings[speaker.speaker_label])
                return (
                  <div
                    key={speaker.speaker_label}
                    className={`rounded-xl border p-4 transition-colors ${
                      isMapped ? 'border-emerald-200 bg-emerald-50/40' : 'border-slate-200 bg-white'
                    }`}
                  >
                    {/* Speaker label */}
                    <div className="mb-3 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <div className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-900 text-xs font-bold text-white">
                          {speaker.speaker_label.slice(-1)}
                        </div>
                        <span className="text-sm font-semibold text-slate-900">
                          {speaker.speaker_label}
                        </span>
                      </div>
                      {isMapped && (
                        <span className="flex items-center gap-1 text-xs font-medium text-emerald-600">
                          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                          Mapped
                        </span>
                      )}
                    </div>

                    {/* Sample quotes */}
                    {speaker.samples.length > 0 && (
                      <div className="mb-3 space-y-1.5">
                        {speaker.samples.slice(0, 2).map((sample, i) => (
                          <blockquote
                            key={i}
                            className="rounded-lg border-l-2 border-slate-300 bg-slate-50 px-3 py-2 text-xs italic text-slate-600"
                          >
                            "{sample.text.length > 100 ? sample.text.slice(0, 100) + '…' : sample.text}"
                          </blockquote>
                        ))}
                      </div>
                    )}

                    {/* Attendee select */}
                    <select
                      value={mappings[speaker.speaker_label] ?? ''}
                      onChange={(e) =>
                        setMappings((prev) => ({
                          ...prev,
                          [speaker.speaker_label]: e.target.value,
                        }))
                      }
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors hover:border-slate-400 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-brand-500"
                    >
                      <option value="">— Select attendee —</option>
                      {attendees.map((att) => (
                        <option key={att.attendance_id} value={att.email}>
                          {att.name ? `${att.name} (${att.email})` : att.email}
                        </option>
                      ))}
                    </select>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-slate-100 px-6 py-4">
          <p className="text-xs text-slate-400">
            {submitCount} of {unmapped.length} mapped
            {!allMapped && submitCount > 0 && ' · Partial mappings allowed'}
          </p>
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" onClick={onClose}>
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={() => submitMutation.mutate()}
              disabled={submitCount === 0}
              loading={submitMutation.isPending}
            >
              {allMapped
                ? 'Save & Re-process'
                : `Save ${submitCount} Mapping${submitCount !== 1 ? 's' : ''}`}
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}

function XIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
    </svg>
  )
}

function CheckIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
    </svg>
  )
}
