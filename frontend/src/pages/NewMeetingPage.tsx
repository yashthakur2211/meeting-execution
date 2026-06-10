import { useRef, useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { meetingsApi } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { useUpgradeModal } from '@/context/SubscriptionContext'
import { useSubscription } from '@/hooks/useSubscription'
import { UpgradeBanner } from '@/components/ui/upgrade-banner'

interface CreateFormData {
  title: string
}

const ACCEPTED_AUDIO = '.mp3,.mp4,.m4a,.wav,.webm'
const ACCEPTED_TRANSCRIPT = '.txt,.vtt,.srt,.docx,.pdf'
const MAX_AUDIO_MB = 500
const MAX_TRANSCRIPT_MB = 10

type UploadMode = 'audio' | 'transcript'

export function NewMeetingPage() {
  const navigate = useNavigate()
  const { open: openUpgrade } = useUpgradeModal()
  const { atMeetingLimit, meetingsUsed, meetingsLimit, isLoading: subLoading } = useSubscription()

  // Open upgrade modal immediately if meeting limit is already reached
  useEffect(() => {
    if (!subLoading && atMeetingLimit) {
      openUpgrade('meetings')
    }
  }, [subLoading, atMeetingLimit])
  const audioRef = useRef<HTMLInputElement>(null)
  const transcriptRef = useRef<HTMLInputElement>(null)
  const icsRef = useRef<HTMLInputElement>(null)
  const abortControllerRef = useRef<AbortController | null>(null)
  const createdMeetingIdRef = useRef<string | null>(null)

  const [uploadMode, setUploadMode] = useState<UploadMode>('audio')
  const [audioFile, setAudioFile] = useState<File | null>(null)
  const [transcriptFile, setTranscriptFile] = useState<File | null>(null)
  const [icsFile, setIcsFile] = useState<File | null>(null)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [isDragOver, setIsDragOver] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CreateFormData>()

  const createMutation = useMutation({
    mutationFn: (data: CreateFormData) => meetingsApi.create(data),
    onSuccess: async (res) => {
      const meetingId: string = res.data.meeting_id
      createdMeetingIdRef.current = meetingId
      const fileSelected = uploadMode === 'audio' ? audioFile : transcriptFile
      if (fileSelected) {
        abortControllerRef.current = new AbortController()
        await uploadMutation.mutateAsync({ meetingId, file: fileSelected, ics: icsFile })
      } else {
        queryClient.invalidateQueries({ queryKey: ['meetings'] })
        navigate(`/meetings/${meetingId}`)
      }
    },
  })

  const uploadMutation = useMutation({
    mutationFn: async ({
      meetingId,
      file,
      ics,
    }: {
      meetingId: string
      file: File
      ics: File | null
    }) => {
      const form = new FormData()
      if (uploadMode === 'audio') {
        form.append('audio_file', file)
        if (ics) form.append('attendees_file', ics)
        return meetingsApi.upload(meetingId, form, abortControllerRef.current?.signal)
      } else {
        form.append('transcript_file', file)
        if (ics) form.append('attendees_file', ics)
        return meetingsApi.uploadTranscript(meetingId, form, abortControllerRef.current?.signal)
      }
    },
    onSuccess: (_, { meetingId }) => {
      queryClient.invalidateQueries({ queryKey: ['meetings'] })
      navigate(`/meetings/${meetingId}`)
    },
    onError: (err: unknown) => {
      if (err instanceof Error && err.name === 'CanceledError') return
      const e = err as { response?: { data?: { detail?: string } } }
      setUploadError(e?.response?.data?.detail ?? 'Upload failed. Please try again.')
    },
  })

  const isUploading = uploadMutation.isPending
  const isLoading = createMutation.isPending || isUploading

  const onSubmit = (data: CreateFormData) => {
    setUploadError(null)
    createMutation.mutate(data)
  }

  const handleStop = async () => {
    abortControllerRef.current?.abort()
    const meetingId = createdMeetingIdRef.current
    if (meetingId) {
      try { await meetingsApi.cancel(meetingId) } catch { /* best effort */ }
    }
    navigate('/meetings')
  }

  const handleAudioChange = (file: File | null) => {
    if (!file) { setAudioFile(null); return }
    if (file.size > MAX_AUDIO_MB * 1024 * 1024) {
      setUploadError(`File is too large. Maximum size is ${MAX_AUDIO_MB} MB.`)
      return
    }
    setUploadError(null)
    setAudioFile(file)
  }

  const handleTranscriptChange = (file: File | null) => {
    if (!file) { setTranscriptFile(null); return }
    if (file.size > MAX_TRANSCRIPT_MB * 1024 * 1024) {
      setUploadError(`File is too large. Maximum size is ${MAX_TRANSCRIPT_MB} MB.`)
      return
    }
    setUploadError(null)
    setTranscriptFile(file)
  }

  const handleModeSwitch = (mode: UploadMode) => {
    setUploadMode(mode)
    setUploadError(null)
    setAudioFile(null)
    setTranscriptFile(null)
  }

  const activeFile = uploadMode === 'audio' ? audioFile : transcriptFile

  type ApiErr = { response?: { status?: number; data?: { detail?: string } } }
  const createErr  = createMutation.error as ApiErr | null
  const uploadErr  = uploadMutation.error as ApiErr | null
  const isQuotaErr = createErr?.response?.status === 429 || uploadErr?.response?.status === 429
  const apiDetail  = createErr?.response?.data?.detail ?? uploadErr?.response?.data?.detail ?? uploadError
  const apiError   = apiDetail

  return (
    <div className="min-h-full p-8">
      {/* Header */}
      <div className="mb-8">
        <button
          onClick={() => navigate('/meetings')}
          className="mb-4 flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 transition-colors"
        >
          <ArrowLeftIcon className="h-3.5 w-3.5" />
          Back to meetings
        </button>
        <h1 className="text-2xl font-bold text-slate-900">New Meeting</h1>
        <p className="mt-1 text-sm text-slate-500">
          Create a meeting and optionally upload a recording or transcript to start AI processing.
        </p>
      </div>

      <div className="max-w-lg">
        {/* Quota wall — blocks form when meeting limit reached */}
        {!subLoading && atMeetingLimit && (
          <div className="mb-6">
            <UpgradeBanner
              variant="red"
              description={`You've used all ${meetingsLimit} meetings this month. Upgrade your plan to create more meetings.`}
              buttonText="Upgrade plan"
              onClick={() => openUpgrade('meetings')}
            />
          </div>
        )}

        <form
          onSubmit={handleSubmit(onSubmit)}
          className="space-y-6 rounded-xl border border-slate-200 bg-white p-8 shadow-card"
          style={!subLoading && atMeetingLimit ? { pointerEvents: 'none', opacity: 0.45 } : undefined}
        >
          {/* Title */}
          <Input
            label="Meeting title"
            placeholder="Q2 Planning, Sprint Retro, Client Call…"
            error={errors.title?.message}
            {...register('title', {
              required: 'Title is required',
              minLength: { value: 2, message: 'Title must be at least 2 characters' },
            })}
          />

          {/* Upload mode toggle */}
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-slate-700">
              Upload type <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-1 gap-1">
              <button
                type="button"
                onClick={() => handleModeSwitch('audio')}
                className={`flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-all ${
                  uploadMode === 'audio'
                    ? 'bg-white text-slate-900 shadow-sm border border-slate-200'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                <AudioIcon className="h-3.5 w-3.5" />
                Recording
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch('transcript')}
                className={`flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-all ${
                  uploadMode === 'transcript'
                    ? 'bg-white text-slate-900 shadow-sm border border-slate-200'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                <DocumentIcon className="h-3.5 w-3.5" />
                Transcript
              </button>
            </div>
            {uploadMode === 'transcript' && (
              <p className="text-xs text-slate-400">
                Upload a .txt, .vtt, or .srt file — AI transcription will be skipped.
              </p>
            )}
          </div>

          {/* File upload zone */}
          <div className="flex flex-col gap-1.5">
            <div
              role="button"
              tabIndex={0}
              onClick={() => {
                if (activeFile) return
                uploadMode === 'audio' ? audioRef.current?.click() : transcriptRef.current?.click()
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !activeFile) {
                  uploadMode === 'audio' ? audioRef.current?.click() : transcriptRef.current?.click()
                }
              }}
              onDragOver={(e) => { e.preventDefault(); setIsDragOver(true) }}
              onDragLeave={() => setIsDragOver(false)}
              onDrop={(e) => {
                e.preventDefault()
                setIsDragOver(false)
                const file = e.dataTransfer.files?.[0] ?? null
                uploadMode === 'audio' ? handleAudioChange(file) : handleTranscriptChange(file)
              }}
              className={`flex cursor-pointer flex-col items-center justify-center gap-2.5 rounded-xl border-2 border-dashed px-6 py-8 text-center transition-all duration-150
                ${isDragOver
                  ? 'border-brand-400 bg-brand-50'
                  : activeFile
                    ? 'border-brand-300 bg-brand-50/50 cursor-default'
                    : 'border-slate-200 bg-slate-50 hover:border-brand-300 hover:bg-brand-50/30'
                }`}
            >
              {activeFile ? (
                <>
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-100">
                    {uploadMode === 'audio'
                      ? <AudioIcon className="h-5 w-5 text-brand-600" />
                      : <DocumentIcon className="h-5 w-5 text-brand-600" />
                    }
                  </div>
                  <div>
                    <p className="text-sm font-medium text-slate-900">{activeFile.name}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {(activeFile.size / (1024 * 1024)).toFixed(1)} MB
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation()
                      uploadMode === 'audio' ? handleAudioChange(null) : handleTranscriptChange(null)
                    }}
                    className="text-xs font-medium text-red-500 hover:text-red-600 hover:underline"
                  >
                    Remove file
                  </button>
                </>
              ) : (
                <>
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100">
                    <UploadIcon className="h-5 w-5 text-slate-400" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-slate-700">
                      Click to upload or drag & drop
                    </p>
                    <p className="mt-0.5 text-xs text-slate-400">
                      {uploadMode === 'audio'
                        ? `MP3, MP4, M4A, WAV, WEBM · Max ${MAX_AUDIO_MB} MB`
                        : `TXT, VTT, SRT, DOCX, PDF · Max ${MAX_TRANSCRIPT_MB} MB`
                      }
                    </p>
                  </div>
                </>
              )}
            </div>
            <input
              ref={audioRef}
              type="file"
              accept={ACCEPTED_AUDIO}
              className="hidden"
              onChange={(e) => handleAudioChange(e.target.files?.[0] ?? null)}
            />
            <input
              ref={transcriptRef}
              type="file"
              accept={ACCEPTED_TRANSCRIPT}
              className="hidden"
              onChange={(e) => handleTranscriptChange(e.target.files?.[0] ?? null)}
            />
          </div>

          {/* Attendees file upload */}
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-slate-700">
              Attendees file{' '}
              <span className="font-normal text-slate-400">(optional — auto-populates attendee list)</span>
            </label>
            <div className="flex items-center gap-3">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => icsRef.current?.click()}
              >
                {icsFile ? 'Change file' : 'Choose file'}
              </Button>
              {icsFile ? (
                <div className="flex min-w-0 flex-1 items-center gap-2">
                  <span className="truncate text-sm text-slate-600">{icsFile.name}</span>
                  <button
                    type="button"
                    onClick={() => setIcsFile(null)}
                    className="shrink-0 text-xs text-slate-400 hover:text-red-500"
                  >
                    ✕
                  </button>
                </div>
              ) : (
                <span className="text-xs text-slate-400">No file selected</span>
              )}
            </div>
            <p className="text-xs text-slate-400">
              Accepted: <span className="font-medium">.csv</span>,{' '}
              <span className="font-medium">.xlsx</span>,{' '}
              <span className="font-medium">.ics</span> — needs an{' '}
              <span className="font-medium">email</span> column (and optionally{' '}
              <span className="font-medium">name</span>).
            </p>
            <input
              ref={icsRef}
              type="file"
              accept=".csv,.xlsx,.xls,.ics"
              className="hidden"
              onChange={(e) => setIcsFile(e.target.files?.[0] ?? null)}
            />
          </div>

          {/* Error */}
          {apiError && (
            isQuotaErr ? (
              <UpgradeBanner
                variant="red"
                description={apiError}
                buttonText="Upgrade plan"
                onClick={() => openUpgrade('meetings')}
              />
            ) : (
              <div className="rounded-lg bg-red-50 px-3 py-2.5 text-sm text-red-700">
                {apiError}
              </div>
            )
          )}

          {/* Upload progress */}
          {isLoading && (
            <div className="flex items-center gap-3 rounded-lg border border-brand-100 bg-brand-50 px-4 py-3">
              <div className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
              <p className="text-sm font-medium text-brand-700">
                {isUploading
                  ? uploadMode === 'audio' ? 'Uploading recording…' : 'Uploading transcript…'
                  : 'Creating meeting…'
                }
              </p>
            </div>
          )}

          {/* Actions */}
          <div className="flex gap-3 pt-1">
            <Button type="submit" loading={isLoading} className="flex-1">
              {activeFile ? 'Create & Upload' : 'Create Meeting'}
            </Button>
            {isUploading ? (
              <Button type="button" variant="danger" onClick={handleStop}>
                Stop
              </Button>
            ) : (
              <Button
                type="button"
                variant="secondary"
                onClick={() => navigate('/meetings')}
                disabled={isLoading}
              >
                Cancel
              </Button>
            )}
          </div>
        </form>

        {/* Help text */}
        <p className="mt-4 text-center text-xs text-slate-400">
          {uploadMode === 'audio'
            ? 'AI will transcribe the recording and extract action items automatically.'
            : 'AI will extract action items and generate a summary from your transcript.'}
        </p>
      </div>
    </div>
  )
}

function UploadIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
    </svg>
  )
}

function AudioIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M9 9l10.5-3m0 6.553v3.75a2.25 2.25 0 01-1.632 2.163l-1.32.377a1.803 1.803 0 01-2.223-1.106c-.42-1.176.246-2.468 1.497-2.817l2.848-.814a2.25 2.25 0 001.83-2.189V6.075L9 8.837v5.116" />
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M9 12.75v3.75a2.25 2.25 0 01-1.632 2.163l-1.32.377a1.803 1.803 0 01-2.223-1.106c-.42-1.176.246-2.468 1.497-2.817l2.848-.814A2.25 2.25 0 009 12.75z" />
    </svg>
  )
}

function DocumentIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
      <path strokeLinecap="round" strokeLinejoin="round"
        d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
    </svg>
  )
}

function ArrowLeftIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M10.5 19.5L3 12m0 0l7.5-7.5M3 12h18" />
    </svg>
  )
}
