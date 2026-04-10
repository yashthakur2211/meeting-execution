"""Internal data-transfer objects for Azure OpenAI extraction results."""

from dataclasses import dataclass, field


@dataclass
class ExtractedTask:
    """A single task extracted from the meeting transcript by GPT-4o."""

    description: str
    assignee_email: str | None        # None means ambiguous/unknown owner
    assignee_name: str | None
    due_date: str | None              # "YYYY-MM-DD" or None
    confidence: float                 # 0.0 – 1.0
    owner_reason: str                 # explicit_mention | linguistic_cue | context_inference | ambiguous
    source_text: str                  # verbatim quote from transcript
    priority: str = "Medium"          # High | Medium | Low
    context: str = ""                 # why this task exists / what led to it


@dataclass
class ExtractedDecision:
    """A decision made during the meeting."""

    decision: str
    context: str = ""                 # what discussion led to this decision


@dataclass
class ExtractedFollowUp:
    """Something that needs checking later — persisted as a follow-up Task."""

    item: str
    owner: str = ""                    # name of responsible person
    assignee_email: str | None = None  # email if known from attendee list
    due: str = ""                      # YYYY-MM-DD or descriptive date
    trigger_type: str = "date"         # 'date' | 'event'
    trigger_condition: str = ""        # "After client responds" (event-based only)
    expected_outcome: str = ""         # what "done" looks like


@dataclass
class ExtractedRisk:
    """A risk, gap, or open question identified in the meeting."""

    issue: str
    impact: str = ""                  # what breaks or is at risk if unaddressed


@dataclass
class ExtractionResult:
    """Full output from the LLM extraction prompt."""

    tasks: list[ExtractedTask] = field(default_factory=list)
    decisions: list[ExtractedDecision] = field(default_factory=list)
    follow_ups: list[ExtractedFollowUp] = field(default_factory=list)
    risks_or_gaps: list[ExtractedRisk] = field(default_factory=list)
    summary: str = ""
