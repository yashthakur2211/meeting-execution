"""Jinja2 email rendering functions.

Templates live in backend/templates/emails/.
Each function renders an HTML string ready to pass to EmailClient.send().
"""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

# Resolve templates directory relative to this file's location
_TEMPLATES_DIR = Path(__file__).parent.parent.parent.parent / "templates" / "emails"

_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATES_DIR)),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_task_assignment(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],          # [{"description": ..., "due_date": ..., "done_url": ..., "blocked_url": ...}]
    organizer_name: str,
    frontend_url: str,
) -> tuple[str, str]:
    """Render task assignment email.

    Returns (html, plain_text) tuple.
    """
    template = _env.get_template("task_assignment.html")
    html = template.render(
        assignee_name=assignee_name,
        meeting_title=meeting_title,
        tasks=tasks,
        organizer_name=organizer_name,
        frontend_url=frontend_url,
    )
    plain = _render_task_assignment_plain(
        assignee_name=assignee_name,
        meeting_title=meeting_title,
        tasks=tasks,
        organizer_name=organizer_name,
    )
    return html, plain


def render_task_reminder(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],
    days_until_due: int | None,
    frontend_url: str,
) -> tuple[str, str]:
    """Render task reminder email.

    Returns (html, plain_text) tuple.
    """
    template = _env.get_template("task_reminder.html")
    html = template.render(
        assignee_name=assignee_name,
        meeting_title=meeting_title,
        tasks=tasks,
        days_until_due=days_until_due,
        frontend_url=frontend_url,
    )
    plain = _render_task_reminder_plain(
        assignee_name=assignee_name,
        meeting_title=meeting_title,
        tasks=tasks,
        days_until_due=days_until_due,
    )
    return html, plain


def render_followup_checkin(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],   # [{"description", "trigger_condition", "expected_outcome", "done_url", "active_url", "blocked_url"}]
    frontend_url: str,
) -> tuple[str, str]:
    """Render a 'Did you follow up?' check-in email for overdue follow-up tasks.

    Returns (html, plain_text) tuple.
    """
    html_parts = [
        f"<html><body style='font-family:sans-serif;color:#333'>",
        f"<p>Hi {assignee_name},</p>",
        f"<p>You have pending follow-up items from <strong>{meeting_title}</strong> "
        "that are now overdue. Could you let us know their status?</p>",
        "<ul style='padding-left:1.2em'>",
    ]
    for task in tasks:
        html_parts.append(f"<li style='margin-bottom:1em'>")
        html_parts.append(f"<strong>{task['description']}</strong>")
        if task.get("trigger_condition"):
            html_parts.append(f"<br><em>Waiting for:</em> {task['trigger_condition']}")
        if task.get("expected_outcome"):
            html_parts.append(f"<br><em>Done when:</em> {task['expected_outcome']}")
        html_parts.append(
            f"<br>"
            f"<a href='{task['done_url']}' style='color:#16a34a'>✓ Done</a> &nbsp;"
            f"<a href='{task['active_url']}' style='color:#2563eb'>⏳ Still in progress</a> &nbsp;"
            f"<a href='{task['blocked_url']}' style='color:#dc2626'>✗ Blocked</a>"
        )
        html_parts.append("</li>")
    html_parts += ["</ul>", f"<p>— Your Meeting Platform</p>", "</body></html>"]

    plain = _render_followup_checkin_plain(
        assignee_name=assignee_name,
        meeting_title=meeting_title,
        tasks=tasks,
    )
    return "".join(html_parts), plain


# ── Plain-text fallbacks ───────────────────────────────────────────────────────

def _render_task_assignment_plain(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],
    organizer_name: str,
) -> str:
    lines = [
        f"Hi {assignee_name},",
        "",
        f'You have been assigned action items from "{meeting_title}".',
        "",
        "Your tasks:",
        "",
    ]
    for i, task in enumerate(tasks, 1):
        due = f" (due {task['due_date']})" if task.get("due_date") else ""
        lines.append(f"{i}. {task['description']}{due}")
        lines.append(f"   Mark done: {task.get('done_url', '')}")
        lines.append(f"   Mark blocked: {task.get('blocked_url', '')}")
        lines.append("")
    lines += [
        f"— {organizer_name}",
        "",
        "You can update your task status without logging in by clicking the links above.",
    ]
    return "\n".join(lines)


def _render_followup_checkin_plain(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],
) -> str:
    lines = [
        f"Hi {assignee_name},",
        "",
        f'You have overdue follow-up items from "{meeting_title}". Please update their status:',
        "",
    ]
    for i, task in enumerate(tasks, 1):
        lines.append(f"{i}. {task['description']}")
        if task.get("trigger_condition"):
            lines.append(f"   Waiting for: {task['trigger_condition']}")
        if task.get("expected_outcome"):
            lines.append(f"   Done when: {task['expected_outcome']}")
        lines.append(f"   Done: {task.get('done_url', '')}")
        lines.append(f"   Still in progress: {task.get('active_url', '')}")
        lines.append(f"   Blocked: {task.get('blocked_url', '')}")
        lines.append("")
    return "\n".join(lines)


def _render_task_reminder_plain(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],
    days_until_due: int | None,
) -> str:
    timing = f" in {days_until_due} day(s)" if days_until_due is not None else ""
    lines = [
        f"Hi {assignee_name},",
        "",
        f'Reminder: you have tasks due{timing} from "{meeting_title}".',
        "",
    ]
    for i, task in enumerate(tasks, 1):
        due = f" (due {task['due_date']})" if task.get("due_date") else ""
        lines.append(f"{i}. {task['description']}{due}")
        lines.append(f"   Mark done: {task.get('done_url', '')}")
        lines.append("")
    return "\n".join(lines)
