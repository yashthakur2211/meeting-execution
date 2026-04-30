"""Google Calendar API client — OAuth 2.0 + REST via httpx.

Scopes requested:
  openid, email, profile
  https://www.googleapis.com/auth/calendar.readonly
  https://www.googleapis.com/auth/calendar.events.readonly
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime
from typing import Any

import httpx

_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_CALENDAR_API = "https://www.googleapis.com/calendar/v3"
_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"

SCOPES = [
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events.readonly",
]


class GoogleCalendarClient:
    """Thin async wrapper around the Google Calendar v3 REST API."""

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

    # ── OAuth ─────────────────────────────────────────────────────────────────

    def get_auth_url(self, state: str) -> str:
        """Return the Google consent-screen URL the user must visit."""
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",  # get refresh_token
            "prompt": "consent",  # force re-consent so refresh_token is always issued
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
                    "grant_type": "refresh_token",
                },
            )
        resp.raise_for_status()
        return resp.json()

    async def get_userinfo(self, access_token: str) -> dict[str, Any]:
        """Return the authenticated user's profile (email, sub, name)."""
        async with httpx.AsyncClient(timeout=15.0) as http:
            resp = await http.get(
                _USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        resp.raise_for_status()
        return resp.json()

    # ── Calendar events ───────────────────────────────────────────────────────

    async def list_events(
        self,
        access_token: str,
        time_min: datetime | None = None,
        time_max: datetime | None = None,
        max_results: int = 250,
    ) -> list[dict[str, Any]]:
        """Return events from the user's primary calendar.

        Paginates automatically up to *max_results* total items.
        """
        params: dict[str, Any] = {
            "maxResults": min(max_results, 250),
            "singleEvents": "true",
            "orderBy": "startTime",
        }
        if time_min:
            params["timeMin"] = time_min.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        if time_max:
            params["timeMax"] = time_max.strftime("%Y-%m-%dT%H:%M:%S.000Z")

        headers = {"Authorization": f"Bearer {access_token}"}
        all_items: list[dict[str, Any]] = []
        next_page_token: str | None = None

        async with httpx.AsyncClient(timeout=30.0) as http:
            while True:
                if next_page_token:
                    params["pageToken"] = next_page_token

                resp = await http.get(
                    f"{_CALENDAR_API}/calendars/primary/events",
                    headers=headers,
                    params=params,
                )
                resp.raise_for_status()
                body = resp.json()
                all_items.extend(body.get("items", []))
                next_page_token = body.get("nextPageToken")
                if not next_page_token or len(all_items) >= max_results:
                    break

        return all_items[:max_results]
