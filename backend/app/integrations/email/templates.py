"""Jinja2 email rendering functions.

Templates live in backend/templates/emails/.
Each function renders an HTML string ready to pass to EmailClient.send().
"""

from __future__ import annotations

import html as _html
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
    tasks: list[
        dict
    ],  # [{"description": ..., "due_date": ..., "done_url": ..., "blocked_url": ...}]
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


def render_meeting_summary(
    *,
    attendee_name: str,
    meeting_title: str,
    summary_content: str,
    organizer_name: str,
    frontend_url: str,
) -> tuple[str, str]:
    """Render a meeting summary email for attendees."""

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    paragraphs = "".join(
        f"<p style='margin:0 0 12px;line-height:1.6'>{_e(p.strip())}</p>"
        for p in summary_content.split("\n")
        if p.strip()
    )

    html = (
        "<html><body style='font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;"
        "color:#18181b;background:#f4f4f5;margin:0;padding:0'>"
        "<div style='max-width:600px;margin:32px auto;background:#fff;border-radius:8px;"
        "overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,0.08)'>"
        "<div style='background:#18181b;padding:28px 32px'>"
        f"<h1 style='margin:0;font-size:20px;color:#fff;font-weight:600'>Meeting Summary</h1>"
        f"<p style='margin:6px 0 0;font-size:13px;color:#a1a1aa'>{_e(meeting_title)}</p>"
        "</div>"
        "<div style='padding:28px 32px'>"
        f"<p style='font-size:16px;margin-bottom:20px'>Hi {_e(attendee_name)},</p>"
        f"<p style='font-size:15px;color:#3f3f46;margin-bottom:20px'>"
        f"Here's a summary of <strong>{_e(meeting_title)}</strong>:</p>"
        "<div style='background:#f8fafc;border:1px solid #e4e4e7;border-radius:6px;"
        "padding:20px 24px;margin-bottom:24px'>"
        f"{paragraphs}"
        "</div>"
        f"<p><a href='{_e(frontend_url)}' style='background:#4f46e5;color:#fff;padding:10px 20px;"
        "border-radius:8px;text-decoration:none;font-weight:600;display:inline-block'>"
        "Open Dashboard</a></p>"
        "</div>"
        "<div style='background:#f4f4f5;padding:20px 32px;font-size:12px;color:#71717a;"
        "border-top:1px solid #e4e4e7'>"
        f"<p style='margin:0'>Sent by {_e(organizer_name)} via Meeting Execution Platform</p>"
        "</div>"
        "</div></body></html>"
    )
    plain = (
        f"Hi {attendee_name},\n\n"
        f'Here\'s a summary of "{meeting_title}":\n\n'
        f"{summary_content}\n\n"
        f"Open your dashboard: {frontend_url}\n\n"
        f"— {organizer_name}"
    )
    return html, plain


def render_meeting_report(
    *,
    organizer_name: str,
    meeting_title: str,
    summary_content: str | None,
    tasks: list[dict],
    frontend_url: str,
) -> tuple[str, str]:
    """Render a full meeting report email for the organizer."""

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    PRIORITY_COLORS = {"High": "#dc2626", "Medium": "#d97706", "Low": "#16a34a"}
    STATUS_LABELS = {
        "pending_approval": "Pending",
        "approved": "Approved",
        "active": "Active",
        "done": "Done",
        "done_pending_review": "Review",
        "blocked": "Blocked",
    }

    # Summary section
    summary_html = ""
    if summary_content:
        paragraphs = "".join(
            f"<p style='margin:0 0 10px;line-height:1.6'>{_e(p.strip())}</p>"
            for p in summary_content.split("\n")
            if p.strip()
        )
        summary_html = (
            "<h2 style='font-size:16px;font-weight:600;margin:0 0 12px'>Meeting Summary</h2>"
            "<div style='background:#f8fafc;border:1px solid #e4e4e7;border-radius:6px;"
            f"padding:16px 20px;margin-bottom:24px'>{paragraphs}</div>"
        )

    # Tasks section
    task_rows = ""
    for task in tasks:
        priority = task.get("priority") or ""
        p_color = PRIORITY_COLORS.get(priority, "#71717a")
        status_label = STATUS_LABELS.get(task.get("status", ""), task.get("status", ""))
        task_type_label = (
            "Follow-up" if task.get("task_type") == "follow_up" else "Task"
        )
        due = f"Due: {_e(task['due_date'])}" if task.get("due_date") else "No due date"
        task_rows += (
            "<tr style='border-bottom:1px solid #e4e4e7'>"
            f"<td style='padding:12px 16px;vertical-align:top'>"
            f"<span style='font-weight:500'>{_e(task['description'])}</span>"
            f"{'<br><small style=color:#71717a>' + _e(task['context']) + '</small>' if task.get('context') else ''}"
            "</td>"
            f"<td style='padding:12px 16px;white-space:nowrap;color:#71717a;font-size:13px'>"
            f"{_e(task.get('assignee_email') or '—')}</td>"
            f"<td style='padding:12px 16px;white-space:nowrap;font-size:13px'>"
            f"<span style='color:{p_color};font-weight:500'>{_e(priority) or '—'}</span></td>"
            f"<td style='padding:12px 16px;white-space:nowrap;font-size:13px;color:#71717a'>{due}</td>"
            f"<td style='padding:12px 16px;white-space:nowrap;font-size:13px'>{status_label}</td>"
            f"<td style='padding:12px 16px;white-space:nowrap;font-size:12px;color:#71717a'>{task_type_label}</td>"
            "</tr>"
        )

    tasks_html = (
        (
            f"<h2 style='font-size:16px;font-weight:600;margin:0 0 12px'>All Tasks ({len(tasks)})</h2>"
            "<div style='overflow-x:auto'>"
            "<table style='width:100%;border-collapse:collapse;font-size:14px'>"
            "<thead><tr style='background:#f4f4f5'>"
            "<th style='padding:10px 16px;text-align:left;font-size:12px;color:#71717a;font-weight:600'>Task</th>"
            "<th style='padding:10px 16px;text-align:left;font-size:12px;color:#71717a;font-weight:600'>Assignee</th>"
            "<th style='padding:10px 16px;text-align:left;font-size:12px;color:#71717a;font-weight:600'>Priority</th>"
            "<th style='padding:10px 16px;text-align:left;font-size:12px;color:#71717a;font-weight:600'>Due</th>"
            "<th style='padding:10px 16px;text-align:left;font-size:12px;color:#71717a;font-weight:600'>Status</th>"
            "<th style='padding:10px 16px;text-align:left;font-size:12px;color:#71717a;font-weight:600'>Type</th>"
            f"</tr></thead><tbody>{task_rows}</tbody></table></div>"
        )
        if tasks
        else "<p style='color:#71717a'>No tasks recorded for this meeting.</p>"
    )

    html = (
        "<html><body style='font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;"
        "color:#18181b;background:#f4f4f5;margin:0;padding:0'>"
        "<div style='max-width:700px;margin:32px auto;background:#fff;border-radius:8px;"
        "overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,0.08)'>"
        "<div style='background:#18181b;padding:28px 32px'>"
        "<h1 style='margin:0;font-size:20px;color:#fff;font-weight:600'>Full Meeting Report</h1>"
        f"<p style='margin:6px 0 0;font-size:13px;color:#a1a1aa'>{_e(meeting_title)}</p>"
        "</div>"
        "<div style='padding:28px 32px'>"
        f"<p style='font-size:16px;margin-bottom:24px'>Hi {_e(organizer_name)},</p>"
        f"{summary_html}"
        f"{tasks_html}"
        f"<p style='margin-top:24px'><a href='{_e(frontend_url)}' style='background:#4f46e5;color:#fff;"
        "padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:600;display:inline-block'>"
        "Open Dashboard</a></p>"
        "</div>"
        "<div style='background:#f4f4f5;padding:20px 32px;font-size:12px;color:#71717a;"
        "border-top:1px solid #e4e4e7'>"
        "<p style='margin:0'>Meeting Execution Platform</p>"
        "</div>"
        "</div></body></html>"
    )

    plain_lines = [
        f"Hi {organizer_name},",
        "",
        f"Full Meeting Report: {meeting_title}",
        "=" * 40,
        "",
    ]
    if summary_content:
        plain_lines += ["SUMMARY", "-------", summary_content, ""]
    if tasks:
        plain_lines += [f"TASKS ({len(tasks)})", "-------"]
        for i, task in enumerate(tasks, 1):
            due = f" | Due: {task['due_date']}" if task.get("due_date") else ""
            priority = f" | {task['priority']}" if task.get("priority") else ""
            plain_lines.append(f"{i}. {task['description']}")
            plain_lines.append(
                f"   Assignee: {task.get('assignee_email') or '—'}{priority}{due}"
            )
            plain_lines.append(f"   Status: {task.get('status', '—')}")
            plain_lines.append("")
    plain_lines += [f"Open dashboard: {frontend_url}", "", "— The MeetExec Team"]

    return html, "\n".join(plain_lines)


def render_followup_checkin(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[
        dict
    ],  # [{"description", "trigger_condition", "expected_outcome", "done_url", "active_url", "blocked_url"}]
    frontend_url: str,
) -> tuple[str, str]:
    """Render a 'Did you follow up?' check-in email for overdue follow-up tasks.

    Returns (html, plain_text) tuple.
    """

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    html_parts = [
        "<html><body style='font-family:sans-serif;color:#333'>",
        f"<p>Hi {_e(assignee_name)},</p>",
        f"<p>You have pending follow-up items from <strong>{_e(meeting_title)}</strong> "
        "that are now overdue. Could you let us know their status?</p>",
        "<ul style='padding-left:1.2em'>",
    ]
    for task in tasks:
        html_parts.append("<li style='margin-bottom:1em'>")
        html_parts.append(f"<strong>{_e(task['description'])}</strong>")
        if task.get("trigger_condition"):
            html_parts.append(
                f"<br><em>Waiting for:</em> {_e(task['trigger_condition'])}"
            )
        if task.get("expected_outcome"):
            html_parts.append(f"<br><em>Done when:</em> {_e(task['expected_outcome'])}")
        # URLs are system-generated (secrets.token_urlsafe) — no escaping needed for href,
        # but we still escape to be safe against unexpected values.
        html_parts.append(
            f"<br>"
            f"<a href='{_e(task['done_url'])}' style='color:#16a34a'>&#10003; Done</a> &nbsp;"
            f"<a href='{_e(task['active_url'])}' style='color:#2563eb'>&#8987; Still in progress</a> &nbsp;"
            f"<a href='{_e(task['blocked_url'])}' style='color:#dc2626'>&#10007; Blocked</a>"
        )
        html_parts.append("</li>")
    html_parts += ["</ul>", "<p>&#8212; Your Meeting Platform</p>", "</body></html>"]

    plain = _render_followup_checkin_plain(
        assignee_name=assignee_name,
        meeting_title=meeting_title,
        tasks=tasks,
    )
    return "".join(html_parts), plain


def render_followup_halftime_reminder(
    *,
    assignee_name: str,
    meeting_title: str,
    tasks: list[dict],
    frontend_url: str,
) -> tuple[str, str]:
    """Render a halftime reminder for follow-up tasks.

    Returns (html, plain_text) tuple.
    """

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    html_parts = [
        "<html><body style='font-family:sans-serif;color:#333;max-width:560px;margin:auto'>",
        f"<p>Hi {_e(assignee_name)},</p>",
        f"<p>You're halfway to the deadline for follow-up items from <strong>{_e(meeting_title)}</strong>. "
        "Here's a quick check-in — please update their status:</p>",
        "<ul style='padding-left:1.2em'>",
    ]
    for task in tasks:
        html_parts.append("<li style='margin-bottom:1.2em'>")
        html_parts.append(f"<strong>{_e(task['description'])}</strong>")
        if task.get("due_date"):
            html_parts.append(
                f"<br><small style='color:#999'>Due: {_e(task['due_date'])}</small>"
            )
        if task.get("trigger_condition"):
            html_parts.append(
                f"<br><em>Waiting for:</em> {_e(task['trigger_condition'])}"
            )
        if task.get("expected_outcome"):
            html_parts.append(f"<br><em>Done when:</em> {_e(task['expected_outcome'])}")
        html_parts.append(
            f"<br style='margin-top:6px'>"
            f"<a href='{_e(task['done_url'])}' style='background:#16a34a;color:#fff;padding:6px 14px;"
            "border-radius:6px;text-decoration:none;font-size:0.85em;display:inline-block;margin-top:6px'>"
            "&#10003; Mark Done &amp; Submit Proof</a> &nbsp;"
            f"<a href='{_e(task['blocked_url'])}' style='color:#dc2626;font-size:0.85em'>"
            "&#10007; Blocked</a>"
        )
        html_parts.append("</li>")
    html_parts += [
        "</ul>",
        "<p style='color:#666;font-size:0.85em'>&#8212; The MeetExec Team</p>",
        "</body></html>",
    ]

    plain_lines = [
        f"Hi {assignee_name},",
        "",
        f'You\'re halfway to the deadline for follow-up items from "{meeting_title}".',
        "Please update their status:",
        "",
    ]
    for i, task in enumerate(tasks, 1):
        due = f" (due {task['due_date']})" if task.get("due_date") else ""
        plain_lines.append(f"{i}. {task['description']}{due}")
        if task.get("trigger_condition"):
            plain_lines.append(f"   Waiting for: {task['trigger_condition']}")
        plain_lines.append(f"   Done + submit proof: {task.get('done_url', '')}")
        plain_lines.append(f"   Blocked: {task.get('blocked_url', '')}")
        plain_lines.append("")
    plain_lines.append("— The MeetExec Team")

    return "".join(html_parts), "\n".join(plain_lines)


def render_followup_escalation(
    *,
    organizer_name: str,
    meeting_title: str,
    tasks: list[dict],
    frontend_url: str,
) -> tuple[str, str]:
    """Render an escalation email to the meeting organizer for overdue follow-ups.

    Returns (html, plain_text) tuple.
    """

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    html_parts = [
        "<html><body style='font-family:sans-serif;color:#333;max-width:560px;margin:auto'>",
        f"<p>Hi {_e(organizer_name)},</p>",
        f"<p>The following follow-up items from <strong>{_e(meeting_title)}</strong> are "
        "<strong style='color:#dc2626'>overdue</strong> and the assignees have not responded. "
        "You may want to follow up directly:</p>",
        "<ul style='padding-left:1.2em'>",
    ]
    for task in tasks:
        html_parts.append("<li style='margin-bottom:1em'>")
        html_parts.append(f"<strong>{_e(task['description'])}</strong>")
        html_parts.append(
            f"<br><small>Assigned to: {_e(task.get('assignee_email', 'unknown'))}</small>"
        )
        if task.get("due_date"):
            html_parts.append(
                f"<br><small style='color:#dc2626'>Was due: {_e(task['due_date'])}</small>"
            )
        if task.get("expected_outcome"):
            html_parts.append(
                f"<br><small>Done when: {_e(task['expected_outcome'])}</small>"
            )
        html_parts.append("</li>")
    html_parts += [
        "</ul>",
        f"<p><a href='{_e(frontend_url)}' style='color:#4f46e5'>Open MeetExec dashboard</a></p>",
        "<p style='color:#666;font-size:0.85em'>&#8212; The MeetExec Team</p>",
        "</body></html>",
    ]

    plain_lines = [
        f"Hi {organizer_name},",
        "",
        f'The following follow-up items from "{meeting_title}" are overdue and the assignees have not responded.',
        "You may want to follow up directly:",
        "",
    ]
    for i, task in enumerate(tasks, 1):
        due = f" (was due {task['due_date']})" if task.get("due_date") else ""
        plain_lines.append(f"{i}. {task['description']}{due}")
        plain_lines.append(f"   Assigned to: {task.get('assignee_email', 'unknown')}")
        if task.get("expected_outcome"):
            plain_lines.append(f"   Done when: {task['expected_outcome']}")
        plain_lines.append("")
    plain_lines.append(f"Open your dashboard: {frontend_url}")
    plain_lines.append("")
    plain_lines.append("— The MeetExec Team")

    return "".join(html_parts), "\n".join(plain_lines)


def render_proof_submitted(
    *,
    organizer_name: str,
    meeting_title: str,
    task_description: str,
    assignee_email: str,
    proof_text: str,
    dashboard_url: str,
) -> tuple[str, str]:
    """Render notification to organizer when an assignee submits proof of completion.

    Returns (html, plain_text) tuple.
    """

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    html = (
        "<html><body style='font-family:sans-serif;color:#333;max-width:560px;margin:auto'>"
        f"<p>Hi {_e(organizer_name)},</p>"
        f"<p><strong>{_e(assignee_email)}</strong> has submitted proof of completion for a "
        f"follow-up task from <strong>{_e(meeting_title)}</strong> and is awaiting your review.</p>"
        "<div style='background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin:16px 0'>"
        f"<p style='margin:0 0 8px;font-weight:600;color:#1e293b'>{_e(task_description)}</p>"
        f"<p style='margin:0;font-size:0.9em;color:#475569'><strong>Proof provided:</strong><br>"
        f"{_e(proof_text)}</p>"
        "</div>"
        f"<p><a href='{_e(dashboard_url)}' style='background:#4f46e5;color:#fff;padding:10px 20px;"
        "border-radius:8px;text-decoration:none;font-weight:600;display:inline-block'>"
        "Review &amp; Approve</a></p>"
        "<p style='color:#666;font-size:0.85em'>&#8212; The MeetExec Team</p>"
        "</body></html>"
    )
    plain = (
        f"Hi {organizer_name},\n\n"
        f'{assignee_email} has submitted proof of completion for a follow-up task from "{meeting_title}".\n\n'
        f"Task: {task_description}\n\n"
        f"Proof provided:\n{proof_text}\n\n"
        f"Review and approve in your dashboard:\n{dashboard_url}\n\n"
        "— The MeetExec Team"
    )
    return html, plain


def render_verification_email(
    *,
    name: str,
    verify_url: str,
) -> tuple[str, str]:
    """Render an email-verification email.

    Returns (html, plain_text) tuple.
    """

    def _e(val: object) -> str:
        return _html.escape(str(val or ""))

    html = (
        "<html><body style='font-family:sans-serif;color:#333;max-width:480px;margin:auto'>"
        f"<p>Hi {_e(name)},</p>"
        "<p>Thanks for signing up for <strong>MeetExec</strong>. "
        "Please verify your email address to activate your account:</p>"
        f"<p style='text-align:center;margin:2em 0'>"
        f"<a href='{_e(verify_url)}' "
        "style='background:#4f46e5;color:#fff;padding:12px 28px;border-radius:8px;"
        "text-decoration:none;font-weight:600;display:inline-block'>"
        "Verify Email Address</a></p>"
        "<p style='color:#666;font-size:0.85em'>This link expires in 24 hours. "
        "If you didn't create an account you can safely ignore this email.</p>"
        "<p>&#8212; The MeetExec Team</p>"
        "</body></html>"
    )
    plain = (
        f"Hi {name},\n\n"
        "Please verify your email address to activate your MeetExec account:\n\n"
        f"{verify_url}\n\n"
        "This link expires in 24 hours.\n"
        "If you didn't create an account you can safely ignore this email.\n\n"
        "— The MeetExec Team"
    )
    return html, plain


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
