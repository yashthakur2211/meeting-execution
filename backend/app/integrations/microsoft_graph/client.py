"""Microsoft Graph API client — OAuth 2.0 + REST via httpx.

Scopes requested:
  openid, email, profile, offline_access
  Calendars.Read, OnlineMeetings.Read, User.Read

Uses the /common tenant endpoint so both personal accounts and work/school
accounts (Azure AD) can connect.
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime
from typing import Any

import httpx

_AUTH_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
_TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
_GRAPH_API = "https://graph.microsoft.com/v1.0"

SCOPES = [
    "openid",
    "email",
    "profile",
    "offline_access",  # refresh_token
    "Calendars.Read",
    "OnlineMeetings.Read",
    "User.Read",
]


class MicrosoftGraphClient:
    """Thin async wrapper around the Microsoft Graph v1.0 REST API."""

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

    # ── OAuth ─────────────────────────────────────────────────────────────────

    def get_auth_url(self, state: str) -> str:
        """Return the Microsoft consent-screen URL the user must visit."""
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "response_mode": "query",
            "state": state,
        }
        return f"{_AUTH_URL}?{urllib.parse.urlencode(params)}"

    async def exchange_code(self, code: str) -> dict[str, Any]:
        """Exchange the authorization code for access + refresh tokens."""
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.post(
                _TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
        resp.raise_for_status()
        return resp.json()

    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        """Use a refresh token to obtain a new access token."""
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.post(
                _TOKEN_URL,
                data={
                    "refresh_token": refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "refresh_token",
                },
            )
        resp.raise_for_status()
        return resp.json()

    async def get_profile(self, access_token: str) -> dict[str, Any]:
        """Return the authenticated user's Graph profile."""
        async with httpx.AsyncClient(timeout=15.0) as http:
            resp = await http.get(
                f"{_GRAPH_API}/me",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"$select": "id,displayName,mail,userPrincipalName"},
            )
        resp.raise_for_status()
        return resp.json()

    # ── Calendar events ───────────────────────────────────────────────────────

    async def list_events(
        self,
        access_token: str,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
        top: int = 250,
    ) -> list[dict[str, Any]]:
        """Return events from /me/events, paging through all results."""
        params: dict[str, Any] = {
            "$top": min(top, 250),
            "$select": (
                "id,subject,bodyPreview,start,end,attendees,"
                "onlineMeeting,organizer,isCancelled,showAs,webLink"
            ),
            "$orderby": "start/dateTime asc",
        }
        if start_dt and end_dt:
            # Graph OData filter for date range
            params["$filter"] = (
                f"start/dateTime ge '{start_dt.strftime('%Y-%m-%dT%H:%M:%S')}' "
                f"and end/dateTime le '{end_dt.strftime('%Y-%m-%dT%H:%M:%S')}'"
            )

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Prefer": 'outlook.timezone="UTC"',
        }
        all_items: list[dict[str, Any]] = []
        url: str | None = f"{_GRAPH_API}/me/events"

        async with httpx.AsyncClient(timeout=30.0) as http:
            while url and len(all_items) < top:
                resp = await http.get(
                    url,
                    headers=headers,
                    params=params if url.endswith("/me/events") else {},
                )
                resp.raise_for_status()
                body = resp.json()
                all_items.extend(body.get("value", []))
                url = body.get("@odata.nextLink")  # pagination

        return all_items[:top]

    # ── Online meeting recordings (best-effort) ────────────────────────────────

    async def get_online_meeting_by_join_url(
        self, access_token: str, join_url: str
    ) -> dict[str, Any] | None:
        """Retrieve an OnlineMeeting object given its joinWebUrl.

        Returns None if the meeting is not found or permissions are insufficient.
        """
        async with httpx.AsyncClient(timeout=15.0) as http:
            resp = await http.get(
                f"{_GRAPH_API}/me/onlineMeetings",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"$filter": f"joinWebUrl eq '{join_url}'"},
            )
        if resp.status_code in (403, 404):
            return None
        resp.raise_for_status()
        items = resp.json().get("value", [])
        return items[0] if items else None
