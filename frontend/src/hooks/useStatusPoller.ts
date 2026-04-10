/**
 * Polls GET /meetings/:id/status every 3 seconds while the meeting is in a
 * transient state (processing, etc.). Stops automatically when a terminal
 * state is reached and invalidates related queries so the UI refreshes.
 */

import { useEffect, useRef } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { meetingsApi } from '@/lib/api'
import type { MeetingStatus } from '@/types'

const POLL_INTERVAL_MS = 3_000

const TERMINAL_STATUSES = new Set<MeetingStatus>([
  'needs_speaker_mapping',
  'needs_review',
  'active',
  'completed',
  'processing_failed',
  'cancelled',
])

export function useStatusPoller(meetingId: string, currentStatus: MeetingStatus) {
  const queryClient = useQueryClient()
  const prevStatus = useRef<MeetingStatus>(currentStatus)

  const shouldPoll = !TERMINAL_STATUSES.has(currentStatus)

  const { data } = useQuery({
    queryKey: ['meeting', 'status', meetingId],
    queryFn: () => meetingsApi.getStatus(meetingId),
    select: (res) => res.data,
    enabled: shouldPoll,
    refetchInterval: shouldPoll ? POLL_INTERVAL_MS : false,
    staleTime: 0,
  })

  useEffect(() => {
    const newStatus = data?.status as MeetingStatus | undefined
    if (!newStatus) return
    if (newStatus === prevStatus.current) return

    prevStatus.current = newStatus

    // Invalidate meeting detail + list so they reload with the new status
    queryClient.invalidateQueries({ queryKey: ['meeting', meetingId] })
    queryClient.invalidateQueries({ queryKey: ['meetings', 'list'] })

    // If we just moved into needs_review, also pre-fetch the tasks
    if (newStatus === 'needs_review') {
      queryClient.invalidateQueries({ queryKey: ['tasks', meetingId] })
    }
  }, [data?.status, meetingId, queryClient])

  return {
    polledStatus: (data?.status as MeetingStatus | undefined) ?? currentStatus,
    progressPercentage: data?.progress_percentage ?? 0,
    isPolling: shouldPoll,
  }
}
