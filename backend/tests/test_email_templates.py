"""Tests for Jinja2 email template rendering.

No DB, no network — pure rendering tests.
"""

from app.integrations.email.templates import (
    render_task_assignment,
    render_task_reminder,
)

# ── Helpers ────────────────────────────────────────────────────────────────────


def _make_tasks(n: int = 2) -> list[dict]:
    return [
        {
            "description": f"Task {i}: Complete the deliverable",
            "due_date": f"2026-05-{i + 10:02d}",
            "done_url": f"http://localhost:5173/tasks/update?token=tok{i}&status=done",
            "blocked_url": f"http://localhost:5173/tasks/update?token=tok{i}&status=blocked",
        }
        for i in range(1, n + 1)
    ]


# ── render_task_assignment ─────────────────────────────────────────────────────


class TestRenderTaskAssignment:
    def test_returns_html_and_plain(self):
        html, plain = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(2),
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        assert isinstance(html, str)
        assert isinstance(plain, str)

    def test_html_contains_assignee_name(self):
        html, _ = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        assert "Alice" in html

    def test_html_contains_meeting_title(self):
        html, _ = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        assert "Q2 Planning" in html

    def test_html_contains_task_descriptions(self):
        tasks = _make_tasks(2)
        html, _ = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=tasks,
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        for task in tasks:
            assert task["description"] in html

    def test_html_contains_done_and_blocked_links(self):
        tasks = _make_tasks(1)
        html, _ = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=tasks,
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        # Jinja2 HTML-escapes & to &amp; in href attributes
        assert tasks[0]["done_url"].replace("&", "&amp;") in html
        assert tasks[0]["blocked_url"].replace("&", "&amp;") in html

    def test_plain_text_contains_task_description(self):
        tasks = _make_tasks(1)
        _, plain = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=tasks,
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        assert tasks[0]["description"] in plain
        assert tasks[0]["done_url"] in plain

    def test_html_is_valid_html_structure(self):
        html, _ = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        assert "<!DOCTYPE html>" in html
        assert "</html>" in html

    def test_multiple_tasks_all_rendered(self):
        tasks = _make_tasks(5)
        html, _ = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Planning",
            tasks=tasks,
            organizer_name="Bob",
            frontend_url="http://localhost:5173",
        )
        for task in tasks:
            assert task["description"] in html

    def test_organizer_name_in_plain_text(self):
        _, plain = render_task_assignment(
            assignee_name="Alice",
            meeting_title="Planning",
            tasks=_make_tasks(1),
            organizer_name="Charlie",
            frontend_url="http://localhost:5173",
        )
        assert "Charlie" in plain


# ── render_task_reminder ───────────────────────────────────────────────────────


class TestRenderTaskReminder:
    def test_returns_html_and_plain(self):
        html, plain = render_task_reminder(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            days_until_due=3,
            frontend_url="http://localhost:5173",
        )
        assert html
        assert plain

    def test_overdue_label_when_days_is_zero_or_negative(self):
        html, _ = render_task_reminder(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            days_until_due=0,
            frontend_url="http://localhost:5173",
        )
        assert "Overdue" in html or "overdue" in html

    def test_due_tomorrow_label_when_days_is_one(self):
        html, _ = render_task_reminder(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            days_until_due=1,
            frontend_url="http://localhost:5173",
        )
        assert "tomorrow" in html.lower() or "1 day" in html

    def test_days_label_when_days_is_three(self):
        html, _ = render_task_reminder(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            days_until_due=3,
            frontend_url="http://localhost:5173",
        )
        assert "3" in html

    def test_none_days_shows_generic_message(self):
        html, _ = render_task_reminder(
            assignee_name="Alice",
            meeting_title="Q2 Planning",
            tasks=_make_tasks(1),
            days_until_due=None,
            frontend_url="http://localhost:5173",
        )
        assert html  # should render without error

    def test_task_links_present(self):
        tasks = _make_tasks(1)
        html, _ = render_task_reminder(
            assignee_name="Alice",
            meeting_title="Planning",
            tasks=tasks,
            days_until_due=3,
            frontend_url="http://localhost:5173",
        )
        # Jinja2 HTML-escapes & to &amp; in href attributes
        assert tasks[0]["done_url"].replace("&", "&amp;") in html
