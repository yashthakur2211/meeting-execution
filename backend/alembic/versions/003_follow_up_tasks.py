"""Convert follow-ups into trackable task records.

Revision ID: 003
Revises: 002
Create Date: 2026-04-09

Changes:
  - tasks.task_type        VARCHAR(20) NOT NULL DEFAULT 'task'  → 'task' | 'follow_up'
  - tasks.trigger_type     VARCHAR(10) nullable                 → 'date' | 'event'
  - tasks.trigger_condition TEXT nullable                       → event description
  - tasks.expected_outcome TEXT nullable                        → what "done" looks like
"""

from alembic import op
import sqlalchemy as sa

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("task_type", sa.VARCHAR(20), nullable=False, server_default="task"),
    )
    op.add_column("tasks", sa.Column("trigger_type", sa.VARCHAR(10), nullable=True))
    op.add_column("tasks", sa.Column("trigger_condition", sa.TEXT(), nullable=True))
    op.add_column("tasks", sa.Column("expected_outcome", sa.TEXT(), nullable=True))

    # Index so the Tasks tab can filter follow-ups efficiently
    op.create_index("ix_tasks_task_type", "tasks", ["task_type"])


def downgrade() -> None:
    op.drop_index("ix_tasks_task_type", table_name="tasks")
    op.drop_column("tasks", "expected_outcome")
    op.drop_column("tasks", "trigger_condition")
    op.drop_column("tasks", "trigger_type")
    op.drop_column("tasks", "task_type")
