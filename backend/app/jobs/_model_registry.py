"""Ensure all ORM models are registered in SQLAlchemy metadata.

Celery workers import job modules lazily, so cross-table ForeignKey references
(e.g. tasks.created_by → users.user_id) fail unless every referenced model's
table is already present in the shared MetaData object.

Import this module at the top of every job file that touches Task or any model
with cross-module FK relationships.  Import order follows FK dependencies.
"""

from app.modules.attendance.models import Attendance
# ruff: noqa: F401
from app.modules.auth.models import User
from app.modules.insights.models import (MeetingDecision, MeetingFollowUp,
                                         MeetingRisk)
from app.modules.meetings.models import Meeting
from app.modules.recordings.models import Recording
from app.modules.speakers.models import SpeakerMapping
from app.modules.summaries.models import MeetingSummary
from app.modules.tasks.models import SecureTaskToken, Task, TaskUpdate
from app.modules.transcripts.models import TranscriptSegment
