/**
 * Centralised React Query hooks for task operations.
 * All mutations automatically invalidate the tasks list on success.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { tasksApi } from '@/lib/api'
import type { Task } from '@/types'

// ── Query keys ────────────────────────────────────────────────────────────────

export const taskKeys = {
  list:    (meetingId: string) => ['tasks', meetingId] as const,
  detail:  (taskId: string)   => ['task', taskId] as const,
  history: (taskId: string)   => ['task-history', taskId] as const,
}

// ── Read ───────────────────────────────────────────────────────────────────────

export function useTasks(meetingId: string, enabled = true) {
  return useQuery({
    queryKey: taskKeys.list(meetingId),
    queryFn: () => tasksApi.list(meetingId, 1, 200).then((r) => r.data),
    enabled,
    select: (d): Task[] => d.items ?? [],
  })
}

export function useTaskHistory(taskId: string) {
  return useQuery({
    queryKey: taskKeys.history(taskId),
    queryFn: () => tasksApi.history(taskId).then((r) => r.data),
  })
}

// ── Mutations ─────────────────────────────────────────────────────────────────

interface UpdatePayload {
  taskId: string
  meetingId: string
  description?: string
  assignee_email?: string
  due_date?: string | null
  status?: string
}

export function useUpdateTask() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ taskId, meetingId: _mid, due_date, ...rest }: UpdatePayload) =>
      tasksApi.update(taskId, { ...rest, due_date: due_date ?? undefined }).then((r) => r.data),
    onSuccess: (_, { meetingId }) => {
      qc.invalidateQueries({ queryKey: taskKeys.list(meetingId) })
    },
  })
}

export function useApproveTask(meetingId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (taskId: string) => tasksApi.approve(taskId).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: taskKeys.list(meetingId) })
    },
  })
}

export function useApproveAllTasks(meetingId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (minConfidence: number = 0.6) =>
      tasksApi.approveAll(meetingId, minConfidence).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: taskKeys.list(meetingId) })
    },
  })
}
