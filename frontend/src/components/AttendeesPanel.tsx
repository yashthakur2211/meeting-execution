/**
 * AttendeesPanel — displayed in the Meeting Overview tab.
 *
 * Features:
 * - Lists current attendees (name + email + source badge)
 * - Import from CSV / Excel / ICS file
 * - Manual add form (name + email)
 */

import { useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { meetingsApi } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { clsx } from 'clsx'
import type { Attendee } from '@/types'

interface Props {
  meetingId: string
  attendees: Attendee[]
}

const SOURCE_LABELS: Record<string, { label: string; color: string }> = {
  calendar_invite: { label: 'Calendar', color: 'bg-sky-50 text-sky-700 ring-sky-200' },
  manual_entry:    { label: 'Manual',   color: 'bg-slate-100 text-slate-600 ring-slate-200' },
  audio_upload:    { label: 'Audio',    color: 'bg-violet-50 text-violet-700 ring-violet-200' },
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const ACCEPTED = '.csv,.xlsx,.xls,.ics'

export function AttendeesPanel({ meetingId, attendees }: Props) {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)

  const [showManualForm, setShowManualForm] = useState(false)
  const [manualName, setManualName]   = useState('')
  const [manualEmail, setManualEmail] = useState('')
  const [manualError, setManualError] = useState('')
  const [importError, setImportError] = useState('')

  const invalidate = () => qc.invalidateQueries({ queryKey: ['attendance', meetingId] })

  // ── File import mutation ──────────────────────────────────────────────────────
  const importMutation = useMutation({
    mutationFn: (file: File) => meetingsApi.importAttendees(meetingId, file),
    onSuccess: () => { setImportError(''); invalidate() },
    onError: (err: any) => {
      const detail = err?.response?.data?.detail
      setImportError(typeof detail === 'string' ? detail : 'Import failed. Check the file format.')
    },
  })

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setImportError('')
    importMutation.mutate(file)
    // Reset input so the same file can be re-imported
    e.target.value = ''
  }

  // ── Manual add mutation ───────────────────────────────────────────────────────
  const addMutation = useMutation({
    mutationFn: (a: { name: string | null; email: string }[]) =>
      meetingsApi.addAttendees(meetingId, a),
    onSuccess: () => {
      setManualName('')
      setManualEmail('')
      setManualError('')
      setShowManualForm(false)
      invalidate()
    },
    onError: () => setManualError('Failed to add attendee. Please try again.'),
  })

  const handleManualSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const email = manualEmail.trim().toLowerCase()
    if (!EMAIL_RE.test(email)) {
      setManualError('Enter a valid email address.')
      return
    }
    if (attendees.some((a) => a.email.toLowerCase() === email)) {
      setManualError('This email is already in the attendee list.')
      return
    }
    addMutation.mutate([{ name: manualName.trim() || null, email }])
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
      {/* Header */}
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-900">
          Attendees
          {attendees.length > 0 && (
            <span className="ml-1.5 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
              {attendees.length}
            </span>
          )}
        </h3>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            loading={importMutation.isPending}
            onClick={() => fileRef.current?.click()}
          >
            <UploadIcon className="mr-1.5 h-3.5 w-3.5" />
            Import File
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => { setShowManualForm((v) => !v); setManualError('') }}
          >
            <PlusIcon className="mr-1.5 h-3.5 w-3.5" />
            Add Manually
          </Button>
        </div>
        {/* Hidden file input */}
        <input
          ref={fileRef}
          type="file"
          accept={ACCEPTED}
          className="hidden"
          onChange={handleFileChange}
        />
      </div>

      {/* Import hint */}
      <p className="mb-3 text-xs text-slate-400">
        Supported formats: CSV, Excel (.xlsx), ICS calendar invite.
        Columns needed: <span className="font-medium">email</span>{' '}
        and optionally <span className="font-medium">name</span>.
      </p>

      {/* Import error */}
      {importError && (
        <div className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700">
          {importError}
        </div>
      )}

      {/* Manual add form */}
      {showManualForm && (
        <form
          onSubmit={handleManualSubmit}
          className="mb-4 flex flex-wrap items-end gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3"
        >
          <div className="flex-1 min-w-[140px]">
            <Input
              label="Name (optional)"
              placeholder="Jane Smith"
              value={manualName}
              onChange={(e) => setManualName(e.target.value)}
            />
          </div>
          <div className="flex-1 min-w-[180px]">
            <Input
              label="Email"
              type="email"
              placeholder="jane@example.com"
              value={manualEmail}
              onChange={(e) => { setManualEmail(e.target.value); setManualError('') }}
              error={manualError || undefined}
            />
          </div>
          <div className="flex gap-2 pb-0.5">
            <Button type="submit" size="sm" loading={addMutation.isPending}>
              Add
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => { setShowManualForm(false); setManualError('') }}
            >
              Cancel
            </Button>
          </div>
        </form>
      )}

      {/* Attendee list */}
      {attendees.length === 0 ? (
        <p className="py-6 text-center text-sm italic text-slate-400">
          No attendees yet. Import a file or add manually.
        </p>
      ) : (
        <div className="divide-y divide-slate-50">
          {attendees.map((a) => {
            const src = SOURCE_LABELS[a.source] ?? SOURCE_LABELS.manual_entry
            return (
              <div key={a.attendance_id} className="flex items-center gap-3 py-2.5">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">
                  {(a.name ?? a.email)[0].toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  {a.name && (
                    <p className="truncate text-sm font-medium text-slate-900">{a.name}</p>
                  )}
                  <p className={clsx('truncate text-xs text-slate-500', !a.name && 'text-sm font-medium text-slate-900')}>
                    {a.email}
                  </p>
                </div>
                <span className={clsx('shrink-0 rounded-md px-1.5 py-0.5 text-[10px] font-medium ring-1', src.color)}>
                  {src.label}
                </span>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

function UploadIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
    </svg>
  )
}

function PlusIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
    </svg>
  )
}
