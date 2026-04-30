"""Email client adapter: ACS (primary) → SendGrid → Resend → SMTP (local dev).

The adapter tries each provider in order and falls back on failure.
In local dev (ENV=development and no API keys set), it falls through to SMTP
which can point at a local MailHog / Mailpit instance.

Usage:
    from app.integrations.email.client import email_client
    await email_client.send(EmailMessage(to="user@example.com", subject="Hi", html="<p>Hi</p>"))
"""

from __future__ import annotations

import asyncio
import base64
import smtplib
import ssl
from dataclasses import dataclass, field
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config.settings import settings
from app.core.logging import get_logger

log = get_logger(__name__)


@dataclass
class EmailMessage:
    to: str
    subject: str
    html: str
    text: str = ""
    from_name: str = "Meeting Platform"
    from_email: str = "noreply@meetingplatform.app"
    # Each entry: {"filename": str, "content": bytes, "content_type": str}
    attachments: list[dict] = field(default_factory=list)


class EmailClient:
    """Provider-agnostic email sender with automatic fallback chain."""

    async def send(self, message: EmailMessage) -> None:
        """Send an email, trying providers in order until one succeeds."""
        providers = self._build_provider_chain()
        last_exc: Exception | None = None

        for provider_name, send_fn in providers:
            try:
                await send_fn(message)
                log.info(
                    "email.sent",
                    provider=provider_name,
                    to=message.to,
                    subject=message.subject,
                )
                return
            except Exception as exc:
                log.warning(
                    "email.provider_failed",
                    provider=provider_name,
                    error=str(exc),
                )
                last_exc = exc

        raise RuntimeError(
            f"All email providers failed. Last error: {last_exc}"
        ) from last_exc

    # ── Provider chain ─────────────────────────────────────────────────────────

    def _build_provider_chain(self):
        """Return list of (name, async_send_fn) in priority order."""
        chain = []

        if (
            settings.AZURE_COMMUNICATION_CONNECTION_STRING
            and settings.AZURE_COMMUNICATION_SENDER
        ):
            chain.append(("azure_communication", self._send_acs))

        if settings.SENDGRID_API_KEY:
            chain.append(("sendgrid", self._send_sendgrid))

        if settings.RESEND_API_KEY:
            chain.append(("resend", self._send_resend))

        # SMTP always available as final fallback (MailHog in dev)
        chain.append(("smtp", self._send_smtp))

        return chain

    # ── Azure Communication Services ───────────────────────────────────────────

    async def _send_acs(self, message: EmailMessage) -> None:
        from azure.communication.email import (
            EmailClient as ACSEmailClient,  # type: ignore[import]
        )

        def _send_sync() -> None:
            client = ACSEmailClient.from_connection_string(
                settings.AZURE_COMMUNICATION_CONNECTION_STRING
            )
            email_message = {
                "senderAddress": settings.AZURE_COMMUNICATION_SENDER,
                "recipients": {
                    "to": [{"address": message.to, "displayName": message.to}],
                },
                "content": {
                    "subject": message.subject,
                    "html": message.html,
                    **({"plainText": message.text} if message.text else {}),
                },
                "replyTo": [
                    {"address": message.from_email, "displayName": message.from_name}
                ],
            }
            if message.attachments:
                email_message["attachments"] = [
                    {
                        "name": a["filename"],
                        "contentType": a["content_type"],
                        "contentInBase64": base64.b64encode(a["content"]).decode(),
                    }
                    for a in message.attachments
                ]
            poller = client.begin_send(email_message)
            result = poller.result()
            if result.get("status") == "Failed":
                raise RuntimeError(f"ACS email failed: {result}")

        await asyncio.get_running_loop().run_in_executor(None, _send_sync)

    # ── SendGrid ───────────────────────────────────────────────────────────────

    async def _send_sendgrid(self, message: EmailMessage) -> None:
        import sendgrid  # type: ignore[import]
        from sendgrid.helpers.mail import Content  # type: ignore[import]
        from sendgrid.helpers.mail import Email, Mail, To

        sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
        mail = Mail(
            from_email=Email(message.from_email, message.from_name),
            to_emails=To(message.to),
            subject=message.subject,
        )
        mail.add_content(Content("text/html", message.html))
        if message.text:
            mail.add_content(Content("text/plain", message.text))

        if message.attachments:
            from sendgrid.helpers.mail import (  # type: ignore[import]
                Attachment,
                Disposition,
                FileContent,
                FileName,
                FileType,
            )

            for a in message.attachments:
                att = Attachment(
                    FileContent(base64.b64encode(a["content"]).decode()),
                    FileName(a["filename"]),
                    FileType(a["content_type"]),
                    Disposition("attachment"),
                )
                mail.attachment = att

        response = await asyncio.get_running_loop().run_in_executor(
            None, lambda: sg.client.mail.send.post(request_body=mail.get())
        )
        if response.status_code not in (200, 201, 202):
            raise RuntimeError(
                f"SendGrid returned {response.status_code}: {response.body}"
            )

    # ── Resend ─────────────────────────────────────────────────────────────────

    async def _send_resend(self, message: EmailMessage) -> None:
        import resend  # type: ignore[import]

        resend.api_key = settings.RESEND_API_KEY

        payload: dict = {
            "from": f"{message.from_name} <{message.from_email}>",
            "to": [message.to],
            "subject": message.subject,
            "html": message.html,
            **({"text": message.text} if message.text else {}),
        }
        if message.attachments:
            payload["attachments"] = [
                {
                    "filename": a["filename"],
                    "content": base64.b64encode(a["content"]).decode(),
                }
                for a in message.attachments
            ]
        await asyncio.get_running_loop().run_in_executor(
            None, lambda: resend.Emails.send(payload)
        )

    # ── SMTP (MailHog / Mailpit for local dev) ─────────────────────────────────

    async def _send_smtp(self, message: EmailMessage) -> None:
        host = settings.SMTP_HOST
        port = settings.SMTP_PORT
        user = settings.SMTP_USER
        password = settings.SMTP_PASSWORD
        use_tls = settings.SMTP_TLS

        if message.attachments:
            mime = MIMEMultipart("mixed")
            alt = MIMEMultipart("alternative")
            if message.text:
                alt.attach(MIMEText(message.text, "plain"))
            alt.attach(MIMEText(message.html, "html"))
            mime.attach(alt)
            from email import encoders  # noqa: PLC0415

            for a in message.attachments:
                part = MIMEBase(*a["content_type"].split("/", 1))
                part.set_payload(a["content"])
                encoders.encode_base64(part)
                part.add_header(
                    "Content-Disposition", f'attachment; filename="{a["filename"]}"'
                )
                mime.attach(part)
        else:
            mime = MIMEMultipart("alternative")
            if message.text:
                mime.attach(MIMEText(message.text, "plain"))
            mime.attach(MIMEText(message.html, "html"))

        mime["Subject"] = message.subject
        mime["From"] = f"{message.from_name} <{message.from_email}>"
        mime["To"] = message.to

        def _send_sync() -> None:
            if use_tls:
                ctx = ssl.create_default_context()
                with smtplib.SMTP_SSL(host, port, context=ctx) as server:
                    if user:
                        server.login(user, password)
                    server.sendmail(message.from_email, message.to, mime.as_string())
            else:
                with smtplib.SMTP(host, port) as server:
                    if user:
                        server.login(user, password)
                    server.sendmail(message.from_email, message.to, mime.as_string())

        await asyncio.get_running_loop().run_in_executor(None, _send_sync)


# ── Module-level singleton ─────────────────────────────────────────────────────

email_client = EmailClient()
