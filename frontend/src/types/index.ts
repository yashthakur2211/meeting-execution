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

<<<<<<< HEAD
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

// ── Subscription ───────────────────────────────────────────────────────────────

export interface Plan {
  id: string
  display_name: string
  price_monthly: number
  price_annual: number
  meetings_per_month: number
  max_audio_minutes: number
  max_tasks_per_meeting: number
  max_attendees: number
  max_file_size_mb: number
  storage_days: number
  feature_email_followups: boolean
  feature_ai_summary: boolean
  feature_key_decisions: boolean
  feature_next_steps: boolean
  feature_custom_templates: boolean
  feature_api_access: boolean
  feature_export_pdf: boolean
  feature_export_docx: boolean
  feature_slack_integration: boolean
  feature_admin_dashboard: boolean
  feature_shared_workspace: boolean
  feature_sso: boolean
  feature_rbac: boolean
  feature_audit_logs: boolean
  ai_model: string
  ai_priority_queue: boolean
  rate_limit_per_minute: number
  rate_limit_per_hour: number
  rate_limit_per_day: number
  api_calls_per_month: number
  concurrent_uploads: number
  processing_timeout_mins: number
  support_level: string
  is_team_plan: boolean
  min_seats: number
}

export interface Subscription {
  id: string
  user_id: string
  plan_id: string
  status: string
  billing_cycle: string
  seats: number
  current_period_start: string
  current_period_end: string
  trial_ends_at: string | null
  cancelled_at: string | null
  created_at: string
  updated_at: string
}

export interface UsageSummary {
  meetings_used: number
  meetings_limit: number
  audio_minutes_used: number
  audio_minutes_limit: number
  tasks_created: number
  tasks_limit: number
  emails_sent: number
  api_calls_used: number
  api_calls_limit: number
  storage_mb_used: number
  period_start: string
  period_end: string
}

export interface CurrentSubscription {
  subscription: Subscription
  plan: Plan
  usage: UsageSummary
}

=======
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6
// ── UI helpers ─────────────────────────────────────────────────────────────────

export type BadgeVariant =
  | 'default' | 'success' | 'warning' | 'danger'
  | 'info' | 'purple' | 'outline'
