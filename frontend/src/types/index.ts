// ── Meeting ────────────────────────────────────────────────────────────────────

export type MeetingStatus =
  | 'pending'
  | 'processing'
  | 'needs_speaker_mapping'
  | 'needs_review'
  | 'needs_confirmation'
  | 'active'
  | 'completed'
  | 'processing_failed'
  | 'cancelled'

export interface Meeting {
  meeting_id: string
  title: string
  status: MeetingStatus
  meeting_confidence_score: number | null
  created_at: string
  updated_at: string
}

export interface MeetingStatusResponse {
  meeting_id: string
  status: MeetingStatus
  progress_percentage: number
}

// ── Attendee ───────────────────────────────────────────────────────────────────

export interface Attendee {
  attendance_id: string
  meeting_id: string
  name: string | null
  email: string
  source: string
}

// ── Transcript ─────────────────────────────────────────────────────────────────

export interface TranscriptSegment {
  segment_id: string
  meeting_id: string
  speaker_label: string
  text: string
  start_time: number | null
  end_time: number | null
}

// ── Speaker mapping ────────────────────────────────────────────────────────────

export interface SpeakerSample {
  text: string
  start_time: number | null
}

export interface UnmappedSpeaker {
  speaker_label: string
  samples: SpeakerSample[]
}

export interface UnmappedSpeakersResponse {
  meeting_id: string
  unmapped: UnmappedSpeaker[]
  total_speakers: number
  unmapped_count: number
}

// ── Task ───────────────────────────────────────────────────────────────────────

export type TaskStatus =
  | 'pending_approval'
  | 'needs_confirmation'
  | 'approved'
  | 'active'
  | 'done'
  | 'done_pending_review'
  | 'blocked'
  | 'cancelled'

export type Priority = 'High' | 'Medium' | 'Low'

export interface Task {
  task_id: string
  meeting_id: string
  description: string
  assignee_email: string | null
  due_date: string | null
  confidence: number | null
  confidence_label: string | null
  owner_reason: string | null
  priority: Priority | null
  context: string | null
  task_type: 'task' | 'follow_up'
  trigger_type: 'date' | 'event' | null
  trigger_condition: string | null
  expected_outcome: string | null
  status: TaskStatus
  is_overdue: boolean
  proof_text: string | null
  proof_submitted_at: string | null
  created_at: string
}

// ── Meeting Insights ───────────────────────────────────────────────────────────

export interface MeetingDecision {
  decision: string
  context: string | null
}

export interface MeetingFollowUp {
  item: string
  owner: string | null
  due: string | null
}

export interface MeetingRisk {
  issue: string
  impact: string | null
}

export interface MeetingInsights {
  decisions: MeetingDecision[]
  risks_or_gaps: MeetingRisk[]
}

export interface TokenValidationResponse {
  task_id: string
  description: string
  assignee_email: string | null
  due_date: string | null
  current_status: TaskStatus
  is_expired: boolean
  is_revoked: boolean
  task_type: 'task' | 'follow_up'
  trigger_condition: string | null
  expected_outcome: string | null
}

// ── Calendar integration ───────────────────────────────────────────────────────

export type CalendarProvider = 'google' | 'microsoft'

export interface ConnectedAccount {
  account_id: string
  provider: CalendarProvider
  provider_email: string | null
  is_active: boolean
  scopes: string | null
  created_at: string
}

export interface CalendarParticipant {
  participant_id: string
  email: string | null
  name: string | null
  response_status: string | null
  is_organizer: boolean
}

export interface CalendarEvent {
  event_id: string
  account_id: string
  external_event_id: string
  platform: CalendarProvider
  title: string | null
  description: string | null
  start_time: string
  end_time: string
  meeting_link: string | null
  organizer_email: string | null
  organizer_name: string | null
  status: string | null
  is_completed: boolean
  processed: boolean
  linked_meeting_id: string | null
  last_synced_at: string
  participants: CalendarParticipant[]
}

export interface CalendarEventListResponse {
  items: CalendarEvent[]
  total: number
  page: number
  page_size: number
  upcoming_count: number
  past_count: number
}

export interface CalendarAuthUrlResponse {
  auth_url: string
  provider: CalendarProvider
}

export interface SyncResultResponse {
  synced_accounts: number
  new_events: number
  updated_events: number
  completed_detected: number
}

// ── UI helpers ─────────────────────────────────────────────────────────────────

export type BadgeVariant =
  | 'default' | 'success' | 'warning' | 'danger'
  | 'info' | 'purple' | 'outline'
